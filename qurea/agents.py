"""Agent pipeline: literature -> hypotheses -> experiments -> report.

Orchestration is deterministic Python (each stage runs once, in order);
each stage is an agentic loop driven by the Anthropic SDK tool runner,
where the model decides which tools to call and when it is done. Tools
write to the KnowledgeStore, and each stage only sees the store contents
it needs, so context stays small and every claim in the final report is
backed by a recorded artifact.
"""
from __future__ import annotations

import json
import textwrap

import anthropic
from anthropic import beta_tool

from . import arxiv
from .graph import build_graph, recall, to_mermaid
from .sim.magic import run_magic_experiment, BOUNDS
from .store import KnowledgeStore

MODEL = "claude-opus-4-8"
MAX_TOKENS = 16000
MAX_SIMULATIONS = 12  # hard cap per run; QuTiP sweeps are cheap but not free


class RunContext:
    """Mutable state shared with the tools of the current run."""

    def __init__(self, store: KnowledgeStore, run_id: str, log=print):
        self.store = store
        self.run_id = run_id
        self.log = log
        self.simulations_used = 0


_CTX: RunContext | None = None  # set by run_pipeline; tools read it


# ------------------------------------------------------------------ tools
@beta_tool
def recall_prior_knowledge(query: str) -> str:
    """Search the persistent knowledge base built up by ALL previous
    research runs: recorded claims, tested hypotheses (with verdicts)
    and experiment interpretations. Use this FIRST, before searching
    the literature, so established results are reused instead of
    re-derived.

    Args:
        query: keywords to search for, e.g. 'gradient fidelity thermal'.
    """
    hits = recall(_CTX.store, query)
    _CTX.log(f"  [tool] recall_prior_knowledge: {query!r} "
             f"-> {len(hits)} hits")
    return json.dumps(hits) if hits else "no prior knowledge recorded yet"


@beta_tool
def search_arxiv(query: str, max_results: int = 6) -> str:
    """Search arXiv for papers. Returns JSON list with arxiv_id, title,
    authors, year, summary (abstract) and url.

    Args:
        query: arXiv search query, e.g. 'magnetic gradient induced
            coupling trapped ions'.
        max_results: number of results to return (1-10).
    """
    _CTX.log(f"  [tool] search_arxiv: {query!r}")
    results = arxiv.search(query, max_results=min(int(max_results), 10))
    return json.dumps(results)


@beta_tool
def save_paper(title: str, arxiv_id: str = "", authors: str = "",
               year: str = "", url: str = "") -> str:
    """Record a paper as a source for this research run. Do this for every
    paper you extract claims from, so the report can cite it.

    Args:
        title: full paper title.
        arxiv_id: arXiv identifier, e.g. '2409.10498'.
        authors: comma-separated author list.
        year: publication year.
        url: link to the paper.
    """
    pid = _CTX.store.add_paper(_CTX.run_id, title, arxiv_id or None,
                               authors or None, year or None, url or None)
    _CTX.log(f"  [tool] save_paper #{pid}: {title[:70]}")
    return f"saved paper id={pid}"


@beta_tool
def save_note(claim: str, paper_ref: str, relevance: str) -> str:
    """Record one extracted claim or quantitative fact from a paper.

    Args:
        claim: the specific claim, number, or scaling law, stated
            precisely (e.g. 'J-coupling scales as b^2 / nu_z^2').
        paper_ref: which paper it comes from (arxiv_id or short title).
        relevance: one sentence on why it matters for the research
            question.
    """
    nid = _CTX.store.add_note(_CTX.run_id, claim, paper_ref, relevance)
    _CTX.log(f"  [tool] save_note #{nid}: {claim[:70]}")
    return f"saved note id={nid}"


@beta_tool
def propose_hypothesis(statement: str, rationale: str, testable_via: str,
                       note_ids: str = "") -> str:
    """Record a testable hypothesis derived from the literature notes.

    Args:
        statement: precise, falsifiable statement about MAGIC gate
            behaviour (e.g. 'gate fidelity stays above 0.99 for
            gradients up to 100 T/m at nu_z = 150 kHz').
        rationale: which notes/claims motivate it.
        testable_via: the simulation parameter sweep that would test it,
            within these bounds: """ + json.dumps(BOUNDS) + """
        note_ids: comma-separated ids of the notes that motivate this
            hypothesis (links it into the knowledge graph).
    """
    refs = [int(x) for x in note_ids.replace(" ", "").split(",") if x]
    hid = _CTX.store.add_hypothesis(_CTX.run_id, statement, rationale,
                                    testable_via, note_refs=refs)
    _CTX.log(f"  [tool] propose_hypothesis #{hid}: {statement[:70]}")
    return f"saved hypothesis id={hid}"


@beta_tool
def run_simulation(b_grad_t_per_m: float, nu_z_khz: float,
                   hypothesis_id: int, n_phon: int = 8,
                   n_thermal: float = 0.0) -> str:
    """Run one MAGIC two-qubit gate simulation (QuTiP, full spin-phonon
    Hamiltonian) and record it as an experiment. Returns the result as
    JSON: J-coupling, gate time, fidelity vs the ideal Ising gate, and
    concurrence (entanglement, 1 = maximal).

    Args:
        b_grad_t_per_m: static magnetic-field gradient in T/m (1-300).
        nu_z_khz: axial trap frequency nu_z/2pi in kHz (20-2000).
        hypothesis_id: id of the hypothesis this run tests.
        n_phon: phonon truncation per mode (4-24); 8 is a good default,
            raise it to check convergence.
        n_thermal: mean thermal phonon number of the initial motional
            state (0 = ground-state cooled). NOTE: thermal runs use
            density-matrix evolution and take minutes of wall time;
            use at most 2-3 per run, at modest n_phon.
    """
    if _CTX.simulations_used >= MAX_SIMULATIONS:
        return (f"ERROR: simulation budget of {MAX_SIMULATIONS} runs "
                "exhausted. Conclude with the data you have.")
    _CTX.simulations_used += 1
    _CTX.log(f"  [tool] run_simulation {_CTX.simulations_used}/"
             f"{MAX_SIMULATIONS}: b={b_grad_t_per_m} T/m, "
             f"nu_z={nu_z_khz} kHz, n_phon={n_phon}, n_th={n_thermal}")
    try:
        result = run_magic_experiment(
            b_grad=float(b_grad_t_per_m), nu_z_khz=float(nu_z_khz),
            n_phon=int(n_phon), n_thermal=float(n_thermal))
    except ValueError as exc:
        return f"ERROR: {exc}"
    eid = _CTX.store.add_experiment(
        _CTX.run_id, params=result["inputs"], result=result,
        hypothesis_id=int(hypothesis_id))
    result["experiment_id"] = eid
    return json.dumps(result)


@beta_tool
def conclude_hypothesis(hypothesis_id: int, status: str,
                        interpretation: str) -> str:
    """Record the verdict on a hypothesis after testing it.

    Args:
        hypothesis_id: id of the hypothesis.
        status: one of 'supported', 'refuted', 'inconclusive'.
        interpretation: 2-4 sentences: what the simulations showed,
            with the concrete numbers that justify the verdict.
    """
    if status not in ("supported", "refuted", "inconclusive"):
        return "ERROR: status must be supported | refuted | inconclusive"
    _CTX.store.set_hypothesis_status(int(hypothesis_id), status)
    _CTX.store.add_experiment(  # store the verdict as an artifact too
        _CTX.run_id, params={"verdict_for_hypothesis": int(hypothesis_id)},
        result={"status": status}, hypothesis_id=int(hypothesis_id),
        interpretation=interpretation)
    _CTX.log(f"  [tool] conclude_hypothesis #{hypothesis_id}: {status}")
    return "verdict recorded"


# ------------------------------------------------------------------ stages
def _run_stage(client: anthropic.Anthropic, system: str, prompt: str,
               tools: list) -> str:
    """Drive one agentic stage with the SDK tool runner; return final text."""
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "adaptive"},
        system=system,
        tools=tools,
        messages=[{"role": "user", "content": prompt}],
    )
    last = None
    for message in runner:
        last = message
    return "".join(b.text for b in last.content if b.type == "text")


def run_pipeline(question: str, store: KnowledgeStore, run_id: str,
                 log=print) -> str:
    """Run the full research pipeline; returns the markdown report."""
    global _CTX
    _CTX = RunContext(store, run_id, log=log)
    client = anthropic.Anthropic()

    log("[stage 1/4] literature search")
    _run_stage(
        client,
        system=(
            "You are the literature agent of a scientific research "
            "pipeline on trapped-ion quantum computing. First call "
            "recall_prior_knowledge to check what earlier runs already "
            "established. Then search arXiv with 2-3 well-chosen "
            "queries, pick the most relevant papers, and record them "
            "with save_paper. From each abstract, extract the specific "
            "quantitative claims and scaling laws relevant to the "
            "research question and record each with save_note. Only "
            "record what the abstracts actually state. Finish with a "
            "two-sentence summary."),
        prompt=f"Research question: {question}",
        tools=[recall_prior_knowledge, search_arxiv, save_paper, save_note],
    )

    notes = store.dump_run(run_id)["notes"]
    log(f"[stage 2/4] hypothesis generation ({len(notes)} notes)")
    _run_stage(
        client,
        system=(
            "You are the hypothesis agent. From the recorded literature "
            "notes, propose 2-3 precise, falsifiable hypotheses about "
            "MAGIC two-qubit gate behaviour that can be tested with the "
            "available simulator (ideal unitary two-ion MAGIC gate; "
            "parameters: magnetic gradient, trap frequency, phonon "
            "truncation, initial thermal phonon number). Record each "
            "with propose_hypothesis, linking the note ids that "
            "motivate it. Do not propose hypotheses that need physics "
            "the simulator does not model (no laser noise, no heating, "
            "no dephasing). Check recall_prior_knowledge first and do "
            "not re-propose hypotheses a previous run already settled."),
        prompt=(f"Research question: {question}\n\nLiterature notes:\n"
                + json.dumps(notes, indent=1)),
        tools=[recall_prior_knowledge, propose_hypothesis],
    )

    hyps = store.dump_run(run_id)["hypotheses"]
    log(f"[stage 3/4] experiments ({len(hyps)} hypotheses, "
        f"budget {MAX_SIMULATIONS} simulations)")
    _run_stage(
        client,
        system=(
            "You are the experiment agent. Design and run minimal, "
            "well-chosen simulation sweeps to test each hypothesis "
            "within the simulation budget. Check numerical convergence "
            "where it matters (phonon truncation). After testing each "
            "hypothesis, record a verdict with conclude_hypothesis, "
            "citing concrete numbers."),
        prompt=("Hypotheses to test:\n" + json.dumps(hyps, indent=1)),
        tools=[run_simulation, conclude_hypothesis],
    )

    log("[stage 4/4] report writing")
    dump = store.dump_run(run_id)
    report = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "adaptive"},
        system=(
            "You are the report agent. Write a rigorous, readable "
            "markdown research report from the recorded artifacts of "
            "this run: papers, extracted claims, hypotheses, experiment "
            "results and verdicts. Structure: title, research question, "
            "literature context (cite the recorded papers), hypotheses, "
            "method (state honestly that this is an ideal unitary "
            "two-ion MAGIC simulation without noise channels), results "
            "with a markdown table of the key runs, conclusions per "
            "hypothesis, and limitations. Report only what is in the "
            "artifacts; if data is missing, say so."),
        messages=[{"role": "user", "content":
                   f"Research question: {question}\n\nRecorded artifacts:\n"
                   + json.dumps(dump, indent=1, default=str)}],
    )
    text = "".join(b.text for b in report.content if b.type == "text")

    mermaid = to_mermaid(build_graph(store, run_id))
    return (text + "\n\n## Provenance graph\n\n"
            "Papers -> extracted claims -> hypotheses -> experiments, "
            "as recorded in the knowledge base during this run.\n\n"
            "```mermaid\n" + mermaid + "\n```\n")
