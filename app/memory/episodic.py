"""Episodic memory — similar past ticket resolutions via pgvector."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import psycopg

from app.llm import get_embeddings

_DATA_ROOT = Path(__file__).resolve().parents[2] / "data"
_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "in",
    "on",
    "to",
    "for",
    "is",
    "are",
    "what",
    "which",
    "how",
    "why",
    "with",
    "this",
    "that",
    "it",
    "my",
    "i",
    "we",
}


def _keywords(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]+", text.lower())
    return {w for w in words if w not in _STOPWORDS and len(w) > 2}


def _postgres_similar(ticket_text: str, domain: str, k: int) -> list[dict]:
    dsn = os.getenv("POSTGRES_DSN", "").strip()
    if not dsn:
        raise RuntimeError("POSTGRES_DSN is not set")

    embedding = get_embeddings().embed_query(ticket_text)
    vec_lit = "[" + ",".join(f"{x:.6f}" for x in embedding) + "]"
    sql = """
        SELECT ticket_text, resolution_text,
               1 - (embedding <=> %s::vector) AS score
        FROM past_resolutions
        WHERE domain = %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(sql, (vec_lit, domain, vec_lit, k))
        rows = cur.fetchall()
    return [
        {
            "ticket_text": str(row[0]),
            "resolution_text": str(row[1]),
            "score": float(row[2]),
        }
        for row in rows
    ]


def _filesystem_similar(ticket_text: str, domain: str, k: int) -> list[dict]:
    path = _DATA_ROOT / domain / "historical_tickets.jsonl"
    if not path.is_file():
        return []

    query_keys = _keywords(ticket_text)
    scored: list[tuple[float, dict]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            ticket = f"{row.get('subject', '')} {row.get('body', '')}".strip()
            resolution = row.get("resolution") or row.get("resolution_text") or ""
            haystack = _keywords(ticket)
            score = len(query_keys & haystack) if query_keys else 0.1
            if score <= 0 and query_keys:
                continue
            scored.append(
                (
                    score,
                    {
                        "ticket_text": ticket,
                        "resolution_text": resolution,
                        "score": score,
                    },
                )
            )
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:k]]


def similar_past_cases(ticket_text: str, domain: str, k: int = 3) -> list[dict]:
    """Return the k most similar past ticket/resolution pairs for few-shot prompting."""
    if os.getenv("POSTGRES_DSN", "").strip():
        try:
            rows = _postgres_similar(ticket_text, domain, k)
            if rows:
                return rows
        except Exception:
            pass
    return _filesystem_similar(ticket_text, domain, k)
