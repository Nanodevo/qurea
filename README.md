# QuREA — Quantum Research Agent

An autonomous multi-agent research pipeline that **reads papers, forms
hypotheses, runs real physics simulations, evaluates the results and
writes a cited report** — demonstrated on trapped-ion quantum computing
(the MAGIC scheme, Magnetic Gradient Induced Coupling).

Give it a research question:

```bash
python run.py "What limits two-qubit gate fidelity in the MAGIC scheme?"
```

and it runs the full loop autonomously:

```mermaid
graph LR
    Q[research question] --> L[literature agent<br/>arXiv search + claim extraction]
    L --> H[hypothesis agent<br/>falsifiable, simulator-testable]
    H --> E[experiment agent<br/>QuTiP parameter sweeps]
    E --> R[report agent<br/>cited markdown report]
    KB[(knowledge base<br/>SQLite + provenance graph)] <--> L
    KB <--> H
    KB <--> E
    KB --> R
```

## Why this exists

Modern scientific-intelligence platforms need agents that can connect
literature to computation: read what is known, decide what to test, run
the test, and learn from the result. QuREA is a small, honest,
end-to-end implementation of that loop on real physics — not a mock
"simulation environment" but a QuTiP model of the full spin–phonon
Hamiltonian of two trapped ¹⁷¹Yb⁺ ions in a static magnetic-field
gradient, evolved without rotating-wave or polaron approximations.

## Architecture

**Orchestration** is deterministic Python; **agency** lives inside each
stage, where the model decides which tools to call and when it is done
(Anthropic SDK tool runner, adaptive thinking, Claude Opus 4.8).

| Stage | Tools | Output |
|---|---|---|
| Literature | `recall_prior_knowledge`, `search_arxiv`, `save_paper`, `save_note` | papers + extracted quantitative claims |
| Hypotheses | `recall_prior_knowledge`, `propose_hypothesis` | falsifiable statements linked to the claims that motivate them |
| Experiments | `run_simulation`, `conclude_hypothesis` | recorded QuTiP runs + verdicts (supported / refuted / inconclusive) |
| Report | (reads the knowledge base) | markdown report + provenance graph |

Design decisions worth noting:

- **Everything is an artifact.** Agents cannot put anything in the
  report that was not first recorded in the SQLite knowledge base.
  The report stage sees only recorded artifacts, never the earlier
  conversations — claims without provenance cannot survive the pipeline.
- **Long-term memory as a knowledge graph.** Papers → extracted claims
  → hypotheses → experiments → verdicts form an explicit provenance
  graph (rendered in every report). The database persists across runs,
  and every run starts by querying what earlier runs established
  (`recall_prior_knowledge`), so knowledge accumulates instead of being
  re-derived. Recall is deliberately keyword-based at this corpus size;
  a vector index is the natural upgrade once the corpus outgrows it.
- **Guard-railed simulation tool.** Physical parameter bounds, a
  per-run simulation budget, and validation errors returned to the
  agent as tool results (so it can correct course, not crash).
- **The simulator is a first-class citizen.** `qurea/sim/magic.py` is a
  pure function from trap parameters to gate metrics: J-coupling, gate
  time, fidelity against the ideal Ising-evolved target, and
  concurrence. Building it surfaced two real bugs in an earlier
  baseline script (a Hamiltonian in SI units fed to a ħ=1 solver, and a
  factor-2 + sign error in the analytic J-coupling) — both found
  because the full dynamics refused to match the analytic prediction,
  which is the point of closing the loop.

## Physics

Two ¹⁷¹Yb⁺ ions in a linear Paul trap under a static magnetic-field
gradient acquire an effective Ising coupling (MAGIC scheme; Mintert &
Wunderlich, PRL 87, 257904 (2001); Khromova et al., PRL 108, 220502
(2012)):

J = −(μ_B g_F b)² / (8 m ħ) · (1/ν_com² − 1/ν_str²)

The simulation evolves |++⟩ ⊗ |motional state⟩ under the full
spin–phonon Hamiltonian for t = π/(4|J|) and compares the reduced
two-spin state against the ideal Ising-evolved target. At the
Khromova-like operating point (b = 24 T/m, ν_z/2π = 150 kHz,
ground-state cooling) it reaches F ≈ 0.999, C ≈ 0.998 — the residual
infidelity is genuine spin–phonon entanglement, which is exactly the
kind of higher-order effect the hypothesis loop can then explore
(gradient scaling, thermal occupation, truncation convergence).

**Honest limits:** ideal unitary dynamics only — no motional heating,
no magnetic-field dephasing, no microwave amplitude noise, two ions
only. Lindblad noise channels are the natural next stage.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # add a credential (see below)
python run.py "How does MAGIC gate fidelity scale with the magnetic-field gradient?"
```

Two ways to authenticate (`--backend` overrides the auto-detection):

- **Claude subscription (no API credits):** run
  `.venv/lib/python3.11/site-packages/claude_agent_sdk/_bundled/claude setup-token`
  once and put the printed token in `.env` as `CLAUDE_CODE_OAUTH_TOKEN`.
  The pipeline then runs through the Claude Agent SDK against your plan.
- **API key:** set `ANTHROPIC_API_KEY` in `.env` (pay-as-you-go).

Reports land in `reports/`, the persistent knowledge base in
`data/knowledge.db`.

## Roadmap

- Lindblad noise channels (heating, dephasing, drive noise) in the
  simulator, unlocking noise-budget hypotheses
- Full-text PDF ingestion (currently abstracts)
- Vector-index recall when the knowledge base outgrows keyword search
- Adversarial reviewer agent that attacks the report's claims against
  the recorded evidence before release
- Hardware-in-the-loop validation: closing the loop against a real
  device requires hardware running the same physics as the model, i.e.
  a MAGIC-scheme trapped-ion machine (eleQtron's systems, currently
  cloud-accessible to institutional partners) rather than an
  arbitrary QPU; a superconducting backend would validate a different
  Hamiltonian, not this simulator
