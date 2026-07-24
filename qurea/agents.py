"""Agent pipeline: literature -> hypotheses -> experiments -> report.

Orchestration is deterministic Python (each stage runs once, in order);
each stage is an agentic loop where the model decides which tools to
call and when it is done. Tools write to the KnowledgeStore, and each
stage only sees the store contents it needs, so context stays small and
every claim in the final report is backed by a recorded artifact.

Two interchangeable model backends drive the loops:
  - "api"          Anthropic SDK tool runner (needs ANTHROPIC_API_KEY)
  - "claude-code"  Claude Agent SDK, billed to a Claude subscription
                   through the local Claude Code install (no API key)
The tool implementations, stage prompts and pipeline flow are shared;
only the loop driver differs (see backend_api.py / backend_cc.py).
"""
from __future__ import annotations

import json
import os

from . import arxiv
from .graph import build_graph, recall, to_mermaid
from .sim.magic import run_magic_experiment, BOUNDS
from .store import KnowledgeStore

MODEL = "claude-opus-4-8"  # api backend; claude-code uses the CLI default
MAX_TOKENS = 16000
MAX_SIMULATIONS = 12  # hard cap per run; QuTiP sweeps are cheap but not free


class RunContext:
    """Mutable state shared with the tools of the current run."""

    def __init__(self, store: KnowledgeStore, run_id: str, log=print):
        self.store = store
        self.run_id = run_id
        self.log = log
        self.simulations_used = 0
        self.search_cache: dict[str, str] = {}


_CTX: RunContext | None = None  # set by run_pipeline; tools read it


# ----------------------------------------------- tool implementations
# Plain functions, shared by both backends. Each returns a string.

def impl_recall_prior_knowledge(query: str) -> str:
    hits = recall(_CTX.store, query)
    _CTX.log(f"  [tool] recall_prior_knowledge: {query!r} -> {len(hits)} hits")
    return json.dumps(hits) if hits else "no prior knowledge recorded yet"


def impl_search_arxiv(query: str, max_results: int = 6) -> str:
    key = " ".join(query.lower().split())
    if key in _CTX.search_cache:
        _CTX.log(f"  [tool] search_arxiv (repeat, cached): {query!r}")
        return ("NOTE: you already ran this exact query; identical "
                "results follow. Do NOT search this again - move on to "
                "saving papers and notes.\n" + _CTX.search_cache[key])
    _CTX.log(f"  [tool] search_arxiv: {query!r}")
    results = arxiv.search(query, max_results=min(int(max_results), 10))
    out = json.dumps(results)
    _CTX.search_cache[key] = out
    return out


def impl_save_paper(title: str, arxiv_id: str = "", authors: str = "",
                    year: str = "", url: str = "") -> str:
    pid = _CTX.store.add_paper(_CTX.run_id, title, arxiv_id or None,
                               authors or None, year or None, url or None)
    _CTX.log(f"  [tool] save_paper #{pid}: {title[:70]}")
    return f"saved paper id={pid}"


def impl_save_note(claim: str, paper_ref: str, relevance: str) -> str:
    nid = _CTX.store.add_note(_CTX.run_id, claim, paper_ref, relevance)
    _CTX.log(f"  [tool] save_note #{nid}: {claim[:70]}")
    return f"saved note id={nid}"


def impl_propose_hypothesis(statement: str, rationale: str,
                            testable_via: str, note_ids: str = "") -> str:
    refs = [int(x) for x in str(note_ids).replace(" ", "").split(",") if x]
    hid = _CTX.store.add_hypothesis(_CTX.run_id, statement, rationale,
                                    testable_via, note_refs=refs)
    _CTX.log(f"  [tool] propose_hypothesis #{hid}: {statement[:70]}")
    return f"saved hypothesis id={hid}"


def impl_run_simulation(b_grad_t_per_m: float, nu_z_khz: float,
                        hypothesis_id: int, n_phon: int = 8,
                        n_thermal: float = 0.0) -> str:
    if _CTX.simulations_used >= MAX_SIMULATIONS:
        return (f"ERROR: simulation budget of {MAX_SIMULATIONS} runs "
                "exhausted. Conclude with the data you have.")
    if float(n_thermal) > 0 and int(n_phon) > 12:
        return ("ERROR (no budget consumed): thermal runs (n_thermal>0) "
                "are capped at n_phon<=12; density-matrix evolution at "
                "higher truncation takes hours. Ensure n_phon comfortably "
                "exceeds n_thermal, e.g. n_thermal<=8 with n_phon=12.")
    _CTX.log(f"  [tool] run_simulation {_CTX.simulations_used + 1}/"
             f"{MAX_SIMULATIONS}: b={b_grad_t_per_m} T/m, "
             f"nu_z={nu_z_khz} kHz, n_phon={n_phon}, n_th={n_thermal}")
    try:
        result = run_magic_experiment(
            b_grad=float(b_grad_t_per_m), nu_z_khz=float(nu_z_khz),
            n_phon=int(n_phon), n_thermal=float(n_thermal))
    except Exception as exc:
        # Failed runs (bad parameters, diverging gate time, integrator
        # trouble) do NOT count against the simulation budget.
        _CTX.log(f"  [tool]   -> failed, budget not consumed: {exc}")
        return f"ERROR (no budget consumed): {exc}"
    _CTX.simulations_used += 1
    eid = _CTX.store.add_experiment(
        _CTX.run_id, params=result["inputs"], result=result,
        hypothesis_id=int(hypothesis_id))
    result["experiment_id"] = eid
    return json.dumps(result)


def impl_conclude_hypothesis(hypothesis_id: int, status: str,
                             interpretation: str) -> str:
    if status not in ("supported", "refuted", "inconclusive"):
        return "ERROR: status must be supported | refuted | inconclusive"
    _CTX.store.set_hypothesis_status(int(hypothesis_id), status)
    _CTX.store.add_experiment(  # store the verdict as an artifact too
        _CTX.run_id, params={"verdict_for_hypothesis": int(hypothesis_id)},
        result={"status": status}, hypothesis_id=int(hypothesis_id),
        interpretation=interpretation)
    _CTX.log(f"  [tool] conclude_hypothesis #{hypothesis_id}: {status}")
    return "verdict recorded"


# ------------------------------------------------- tool descriptions
# One registry both backends build their tool definitions from.
# Schema values are python types (str/int/float); all params are
# passed as keyword arguments to the impl function.

TOOL_SPECS = {
    "recall_prior_knowledge": {
        "impl": impl_recall_prior_knowledge,
        "description": (
            "Search the persistent knowledge base built by ALL previous "
            "research runs: recorded claims, tested hypotheses (with "
            "verdicts) and experiment interpretations. Use this FIRST, "
            "before searching the literature, so established results are "
            "reused instead of re-derived."),
        "schema": {"query": str},
        "defaults": {},
    },
    "search_arxiv": {
        "impl": impl_search_arxiv,
        "description": (
            "Search arXiv for papers. Returns a JSON list with arxiv_id, "
            "title, authors, year, summary (abstract) and url."),
        "schema": {"query": str, "max_results": int},
        "defaults": {"max_results": 6},
    },
    "save_paper": {
        "impl": impl_save_paper,
        "description": (
            "Record a paper as a source for this research run. Do this "
            "for every paper you extract claims from, so the report can "
            "cite it."),
        "schema": {"title": str, "arxiv_id": str, "authors": str,
                   "year": str, "url": str},
        "defaults": {"arxiv_id": "", "authors": "", "year": "", "url": ""},
    },
    "save_note": {
        "impl": impl_save_note,
        "description": (
            "Record one extracted claim or quantitative fact from a "
            "paper: the claim stated precisely, which paper it comes "
            "from (paper_ref: arxiv_id or short title), and one sentence "
            "on why it matters (relevance)."),
        "schema": {"claim": str, "paper_ref": str, "relevance": str},
        "defaults": {},
    },
    "propose_hypothesis": {
        "impl": impl_propose_hypothesis,
        "description": (
            "Record a precise, falsifiable hypothesis about MAGIC gate "
            "behaviour derived from the literature notes. testable_via "
            "must describe a simulation sweep within these bounds: "
            + json.dumps(BOUNDS) + ". note_ids: comma-separated ids of "
            "the motivating notes (links the knowledge graph)."),
        "schema": {"statement": str, "rationale": str,
                   "testable_via": str, "note_ids": str},
        "defaults": {"note_ids": ""},
    },
    "run_simulation": {
        "impl": impl_run_simulation,
        "description": (
            "Run one MAGIC two-qubit gate simulation (QuTiP, full "
            "spin-phonon Hamiltonian) and record it as an experiment. "
            "Returns JSON: J-coupling, gate time, fidelity vs the ideal "
            "Ising gate, concurrence (1 = maximally entangled). "
            "b_grad_t_per_m: gradient in T/m (1-300); nu_z_khz: trap "
            "frequency in kHz (20-2000); n_phon: phonon truncation "
            "(4-24, default 8; raise to check convergence); n_thermal: "
            "initial mean thermal phonon number (0 = ground-state "
            "cooled). NOTE: thermal runs (n_thermal > 0) use "
            "density-matrix evolution and take minutes of wall time; "
            "use at most 2-3 per run, at modest n_phon."),
        "schema": {"b_grad_t_per_m": float, "nu_z_khz": float,
                   "hypothesis_id": int, "n_phon": int, "n_thermal": float},
        "defaults": {"n_phon": 8, "n_thermal": 0.0},
    },
    "conclude_hypothesis": {
        "impl": impl_conclude_hypothesis,
        "description": (
            "Record the verdict on a hypothesis after testing it. "
            "status: supported | refuted | inconclusive. interpretation: "
            "2-4 sentences with the concrete numbers that justify the "
            "verdict."),
        "schema": {"hypothesis_id": int, "status": str,
                   "interpretation": str},
        "defaults": {},
    },
}


# ------------------------------------------------------ stage prompts
LIT_SYSTEM = (
    "You are the literature agent of a scientific research pipeline on "
    "trapped-ion quantum computing. First call recall_prior_knowledge "
    "to check what earlier runs already established. Then search arXiv "
    "with 2-3 well-chosen queries, pick the most relevant papers, and "
    "record them with save_paper. From each abstract, extract the "
    "specific quantitative claims and scaling laws relevant to the "
    "research question and record each with save_note. Only record "
    "what the abstracts actually state. Finish with a two-sentence "
    "summary.")

HYP_SYSTEM = (
    "You are the hypothesis agent. From the recorded literature notes, "
    "propose 2-3 precise, falsifiable hypotheses about MAGIC two-qubit "
    "gate behaviour that can be tested with the available simulator "
    "(ideal unitary two-ion MAGIC gate; parameters: magnetic gradient, "
    "trap frequency, phonon truncation, initial thermal phonon "
    "number). Record each with propose_hypothesis, linking the note "
    "ids that motivate it. Do not propose hypotheses that need physics "
    "the simulator does not model (no laser noise, no heating, no "
    "dephasing). Check recall_prior_knowledge first and do not "
    "re-propose hypotheses a previous run already settled.")

EXP_SYSTEM = (
    "You are the experiment agent. Design and run minimal, well-chosen "
    "simulation sweeps to test each hypothesis within the simulation "
    "budget. Check numerical convergence where it matters (phonon "
    "truncation). After testing each hypothesis, record a verdict with "
    "conclude_hypothesis, citing concrete numbers.")

REPORT_SYSTEM = (
    "You are the report agent. Write a rigorous, readable markdown "
    "research report from the recorded artifacts of this run: papers, "
    "extracted claims, hypotheses, experiment results and verdicts. "
    "Structure: title, research question, literature context (cite the "
    "recorded papers), hypotheses, method (state honestly that this is "
    "an ideal unitary two-ion MAGIC simulation without noise "
    "channels), results with a markdown table of the key runs, "
    "conclusions per hypothesis, and limitations. Report only what is "
    "in the artifacts; if data is missing, say so.")

STAGE_TOOLS = {
    "literature": ["recall_prior_knowledge", "search_arxiv",
                   "save_paper", "save_note"],
    "hypotheses": ["recall_prior_knowledge", "propose_hypothesis"],
    "experiments": ["run_simulation", "conclude_hypothesis"],
}


# ---------------------------------------------------------- pipeline
def pick_backend(backend: str = "auto") -> str:
    if backend != "auto":
        return backend
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return "claude-code"  # subscription billing preferred when present
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY")
                   or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    return "api" if has_key else "claude-code"


def run_pipeline(question: str, store: KnowledgeStore, run_id: str,
                 log=print, backend: str = "auto") -> str:
    """Run the full research pipeline; returns the markdown report.

    backend: 'api' (Anthropic SDK tool runner), 'claude-code' (Claude
    Agent SDK on a Claude subscription), or 'auto' (api if credentials
    are present in the environment, else claude-code).
    """
    global _CTX
    _CTX = RunContext(store, run_id, log=log)

    backend = pick_backend(backend)
    log(f"[backend] {backend}")
    if backend == "api":
        from .backend_api import run_stage, run_report
    elif backend == "claude-code":
        from .backend_cc import run_stage, run_report
    else:
        raise ValueError(f"unknown backend: {backend}")

    log("[stage 1/4] literature search")
    run_stage(LIT_SYSTEM, f"Research question: {question}",
              STAGE_TOOLS["literature"])

    notes = store.dump_run(run_id)["notes"]
    log(f"[stage 2/4] hypothesis generation ({len(notes)} notes)")
    run_stage(HYP_SYSTEM,
              (f"Research question: {question}\n\nLiterature notes:\n"
               + json.dumps(notes, indent=1)),
              STAGE_TOOLS["hypotheses"])

    hyps = store.dump_run(run_id)["hypotheses"]
    log(f"[stage 3/4] experiments ({len(hyps)} hypotheses, "
        f"budget {MAX_SIMULATIONS} simulations)")
    run_stage(EXP_SYSTEM,
              "Hypotheses to test:\n" + json.dumps(hyps, indent=1),
              STAGE_TOOLS["experiments"])

    log("[stage 4/4] report writing")
    dump = store.dump_run(run_id)
    text = run_report(
        REPORT_SYSTEM,
        f"Research question: {question}\n\nRecorded artifacts:\n"
        + json.dumps(dump, indent=1, default=str))

    mermaid = to_mermaid(build_graph(store, run_id))
    return (text + "\n\n## Provenance graph\n\n"
            "Papers -> extracted claims -> hypotheses -> experiments, "
            "as recorded in the knowledge base during this run.\n\n"
            "```mermaid\n" + mermaid + "\n```\n")
