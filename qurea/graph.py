"""Knowledge graph view over the store + cross-run recall.

The store's tables already form a provenance graph:

    paper --extracted-from--> note --motivates--> hypothesis
    hypothesis --tested-by--> experiment --supports/refutes--> verdict

This module makes those links explicit (nodes/edges), renders them as a
mermaid diagram for reports, and provides keyword recall across ALL past
runs, which is what gives the agents long-term memory: a new research
run starts by consulting everything previous runs established.
"""
from __future__ import annotations

import json

from .store import KnowledgeStore


def build_graph(store: KnowledgeStore, run_id: str | None = None) -> dict:
    """Nodes and edges for one run (or all runs if run_id is None)."""
    where, args = ("WHERE run_id=?", (run_id,)) if run_id else ("", ())
    q = lambda table: [dict(r) for r in store.conn.execute(
        f"SELECT * FROM {table} {where} ORDER BY id", args).fetchall()]

    papers, notes = q("papers"), q("notes")
    hyps, exps = q("hypotheses"), q("experiments")

    nodes, edges = [], []
    for p in papers:
        nodes.append({"id": f"paper:{p['id']}", "type": "paper",
                      "label": p["title"], "run_id": p["run_id"]})
    paper_by_ref = {}
    for p in papers:
        for key in (p.get("arxiv_id"), p.get("title")):
            if key:
                paper_by_ref[key.lower()] = p["id"]

    for n in notes:
        nodes.append({"id": f"note:{n['id']}", "type": "note",
                      "label": n["claim"], "run_id": n["run_id"]})
        ref = (n.get("paper_ref") or "").lower()
        pid = paper_by_ref.get(ref) or next(
            (v for k, v in paper_by_ref.items() if ref and ref in k), None)
        if pid:
            edges.append({"from": f"paper:{pid}", "to": f"note:{n['id']}",
                          "rel": "extracted_from"})

    for h in hyps:
        nodes.append({"id": f"hyp:{h['id']}", "type": "hypothesis",
                      "label": h["statement"], "status": h["status"],
                      "run_id": h["run_id"]})
        for nid in json.loads(h.get("note_refs") or "[]"):
            edges.append({"from": f"note:{nid}", "to": f"hyp:{h['id']}",
                          "rel": "motivates"})

    for e in exps:
        nodes.append({"id": f"exp:{e['id']}", "type": "experiment",
                      "label": e["params_json"], "run_id": e["run_id"]})
        if e.get("hypothesis_id"):
            edges.append({"from": f"hyp:{e['hypothesis_id']}",
                          "to": f"exp:{e['id']}", "rel": "tested_by"})

    return {"nodes": nodes, "edges": edges}


def recall(store: KnowledgeStore, query: str, limit: int = 12) -> list[dict]:
    """Keyword recall across all runs: notes, hypotheses and verdicts.

    This is the long-term memory surface for the agents. Deliberately
    simple (SQL LIKE over terms): at the current corpus size semantic
    embeddings would add a dependency without adding recall. Swap this
    for a vector index when the corpus outgrows keyword search.
    """
    terms = [t for t in query.lower().split() if len(t) > 2][:6]
    if not terms:
        return []
    hits = []
    for table, text_col, extra in (
            ("notes", "claim", "paper_ref"),
            ("hypotheses", "statement", "status"),
            ("experiments", "interpretation", "hypothesis_id")):
        clause = " OR ".join(f"lower({text_col}) LIKE ?" for _ in terms)
        rows = store.conn.execute(
            f"SELECT * FROM {table} WHERE {text_col} IS NOT NULL "
            f"AND ({clause}) ORDER BY id DESC LIMIT ?",
            [f"%{t}%" for t in terms] + [limit]).fetchall()
        for r in rows:
            d = dict(r)
            hits.append({"kind": table[:-1], "run_id": d["run_id"],
                         "text": d[text_col], extra: d.get(extra)})
    return hits[:limit]


_MERMAID_STYLE = {"paper": "([%s])", "note": "[%s]",
                  "hypothesis": "{{%s}}", "experiment": "[(%s)]"}


def to_mermaid(graph: dict, max_label: int = 55) -> str:
    """Render the graph as a mermaid flowchart for markdown reports."""
    lines = ["graph TD"]
    for n in graph["nodes"]:
        label = n["label"].replace('"', "'")
        if len(label) > max_label:
            label = label[:max_label] + "..."
        if n["type"] == "hypothesis" and n.get("status"):
            label += f" [{n['status']}]"
        shape = _MERMAID_STYLE[n["type"]] % f'"{label}"'
        lines.append(f"    {n['id'].replace(':', '_')}{shape}")
    for e in graph["edges"]:
        lines.append(f"    {e['from'].replace(':', '_')} -->"
                     f"|{e['rel']}| {e['to'].replace(':', '_')}")
    return "\n".join(lines)
