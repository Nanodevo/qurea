"""Minimal arXiv API client (Atom feed, stdlib only)."""
from __future__ import annotations

import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ATOM = "{http://www.w3.org/2005/Atom}"
API = "https://export.arxiv.org/api/query"


def search(query: str, max_results: int = 8) -> list[dict]:
    """Search arXiv; returns id, title, authors, year, summary, url."""
    params = urllib.parse.urlencode({
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
    })
    req = urllib.request.Request(
        f"{API}?{params}", headers={"User-Agent": "qurea/0.1 (research demo)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        tree = ET.fromstring(resp.read())

    results = []
    for entry in tree.findall(f"{ATOM}entry"):
        raw_id = entry.findtext(f"{ATOM}id", "")
        arxiv_id = raw_id.rsplit("/abs/", 1)[-1]
        results.append({
            "arxiv_id": arxiv_id,
            "title": " ".join((entry.findtext(f"{ATOM}title") or "").split()),
            "authors": ", ".join(
                a.findtext(f"{ATOM}name", "")
                for a in entry.findall(f"{ATOM}author")),
            "year": (entry.findtext(f"{ATOM}published") or "")[:4],
            "summary": " ".join(
                (entry.findtext(f"{ATOM}summary") or "").split()),
            "url": raw_id,
        })
    return results
