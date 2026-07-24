#!/usr/bin/env python3
"""QuREA - Quantum Research Agent.

Usage:
    python run.py "What limits two-qubit gate fidelity in the MAGIC scheme?"

Requires Anthropic API credentials (ANTHROPIC_API_KEY, or an
`ant auth login` profile). The run writes its knowledge base to
data/knowledge.db and the report to reports/.
"""
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent


def load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from .env into the environment (no deps)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


load_dotenv(ROOT / ".env")

from qurea.agents import run_pipeline  # noqa: E402  (needs env for client)
from qurea.store import KnowledgeStore  # noqa: E402


def main() -> int:
    args = sys.argv[1:]
    backend = "auto"
    if "--backend" in args:
        i = args.index("--backend")
        backend = args[i + 1]
        del args[i:i + 2]
    if not args:
        print(__doc__)
        print("Options: --backend api|claude-code|auto  "
              "(auto: api if ANTHROPIC_API_KEY is set, else claude-code)")
        return 1
    question = " ".join(args)

    run_id = time.strftime("%Y%m%d-%H%M%S")
    store = KnowledgeStore(ROOT / "data" / "knowledge.db")

    print(f"run {run_id}: {question}\n")
    t0 = time.time()
    report = run_pipeline(question, store, run_id, backend=backend)

    slug = re.sub(r"[^a-z0-9]+", "-", question.lower()).strip("-")[:60]
    out = ROOT / "reports" / f"{run_id}-{slug}.md"
    out.write_text(report)
    print(f"\ndone in {time.time() - t0:.0f}s -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
