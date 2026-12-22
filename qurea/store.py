"""SQLite knowledge store: papers, notes, hypotheses, experiments.

Every artifact the agents produce is persisted here, so a research run
leaves an auditable trail: which papers were read, what claims were
extracted, which hypotheses were proposed, and what every simulation
returned. The report generator reads back from this store rather than
from the conversation, which keeps the pipeline honest: nothing can
appear in the report that was not recorded.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    arxiv_id TEXT,
    title TEXT NOT NULL,
    authors TEXT,
    year TEXT,
    url TEXT,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    paper_ref TEXT,
    claim TEXT NOT NULL,
    relevance TEXT,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    statement TEXT NOT NULL,
    rationale TEXT,
    testable_via TEXT,
    note_refs TEXT,
    status TEXT DEFAULT 'proposed',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    hypothesis_id INTEGER,
    params_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    interpretation TEXT,
    created_at REAL NOT NULL
);
"""


class KnowledgeStore:
    def __init__(self, db_path: str | Path):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def add_paper(self, run_id, title, arxiv_id=None, authors=None,
                  year=None, url=None) -> int:
        cur = self.conn.execute(
            "INSERT INTO papers (run_id, arxiv_id, title, authors, year, url,"
            " created_at) VALUES (?,?,?,?,?,?,?)",
            (run_id, arxiv_id, title, authors, year, url, time.time()))
        self.conn.commit()
        return cur.lastrowid

    def add_note(self, run_id, claim, paper_ref=None, relevance=None) -> int:
        cur = self.conn.execute(
            "INSERT INTO notes (run_id, paper_ref, claim, relevance,"
            " created_at) VALUES (?,?,?,?,?)",
            (run_id, paper_ref, claim, relevance, time.time()))
        self.conn.commit()
        return cur.lastrowid

    def add_hypothesis(self, run_id, statement, rationale=None,
                       testable_via=None, note_refs=None) -> int:
        cur = self.conn.execute(
            "INSERT INTO hypotheses (run_id, statement, rationale,"
            " testable_via, note_refs, created_at) VALUES (?,?,?,?,?,?)",
            (run_id, statement, rationale, testable_via,
             json.dumps(note_refs or []), time.time()))
        self.conn.commit()
        return cur.lastrowid

    def set_hypothesis_status(self, hypothesis_id: int, status: str):
        self.conn.execute("UPDATE hypotheses SET status=? WHERE id=?",
                          (status, hypothesis_id))
        self.conn.commit()

    def add_experiment(self, run_id, params: dict, result: dict,
                       hypothesis_id=None, interpretation=None) -> int:
        cur = self.conn.execute(
            "INSERT INTO experiments (run_id, hypothesis_id, params_json,"
            " result_json, interpretation, created_at) VALUES (?,?,?,?,?,?)",
            (run_id, hypothesis_id, json.dumps(params, sort_keys=True),
             json.dumps(result, sort_keys=True), interpretation, time.time()))
        self.conn.commit()
        return cur.lastrowid

    def dump_run(self, run_id: str) -> dict:
        """Everything recorded for one run, as plain dicts."""
        out = {}
        for table in ("papers", "notes", "hypotheses", "experiments"):
            rows = self.conn.execute(
                f"SELECT * FROM {table} WHERE run_id=? ORDER BY id",
                (run_id,)).fetchall()
            out[table] = [dict(r) for r in rows]
        return out
