#!/usr/bin/env python3
"""QuREA - Quantum Research Agent.

Usage:
    python run.py "What limits two-qubit gate fidelity in the MAGIC scheme?"

Requires Anthropic API credentials (ANTHROPIC_API_KEY, or an
`ant auth login` profile). The run writes its knowledge base to
data/knowledge.db and the report to reports/.
"""
import re
import sys
import time
from pathlib import Path

from qurea.agents import run_pipeline
from qurea.store import KnowledgeStore

ROOT = Path(__file__).parent


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    question = " ".join(sys.argv[1:])

    run_id = time.strftime("%Y%m%d-%H%M%S")
    store = KnowledgeStore(ROOT / "data" / "knowledge.db")

    print(f"run {run_id}: {question}\n")
    t0 = time.time()
    report = run_pipeline(question, store, run_id)

    slug = re.sub(r"[^a-z0-9]+", "-", question.lower()).strip("-")[:60]
    out = ROOT / "reports" / f"{run_id}-{slug}.md"
    out.write_text(report)
    print(f"\ndone in {time.time() - t0:.0f}s -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
