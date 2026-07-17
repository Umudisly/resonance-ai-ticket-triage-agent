"""Shared vector / filesystem search used by search_local_docs and search_runbooks."""

from __future__ import annotations

import os
import re
from pathlib import Path

import psycopg

from app.llm import get_embeddings
from app.tools._data import DATA_ROOT


def _sanitize_table(table: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table):
        raise ValueError(f"invalid table name: {table!r}")
    return table


def _postgres_search(query: str, k: int, table: str) -> list[dict]:
    table = _sanitize_table(table)
    dsn = os.getenv("POSTGRES_DSN", "").strip()
    if not dsn:
        raise RuntimeError("POSTGRES_DSN is not set")

    embedding = get_embeddings().embed_query(query)
    vec_lit = "[" + ",".join(f"{x:.6f}" for x in embedding) + "]"
    sql = f"""
        SELECT chunk_id, source_url,
               1 - (embedding <=> %s::vector) AS score,
               text
        FROM {table}
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(sql, (vec_lit, vec_lit, k))
        rows = cur.fetchall()
    return [
        {
            "chunk_id": str(row[0]),
            "source_url": str(row[1]),
            "score": float(row[2]),
            "text": str(row[3]),
        }
        for row in rows
    ]


def _runbook_dir_for_table(table: str, domain: str | None) -> Path | None:
    if not table.startswith("runbooks_"):
        return None
    if domain:
        return DATA_ROOT / domain / "runbooks"
    suffix = table.removeprefix("runbooks_")
    domain_guess = suffix.replace("_", "-")
    return DATA_ROOT / domain_guess / "runbooks"


def _filesystem_search(query: str, k: int, table: str, domain: str | None) -> list[dict]:
    runbook_dir = _runbook_dir_for_table(table, domain)
    if runbook_dir and runbook_dir.is_dir():
        keywords = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9\-]+", query) if len(w) > 2]
        scored: list[tuple[float, dict]] = []
        for path in sorted(runbook_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            source_url = "https://internal.example.com/runbooks/unknown"
            first_line = text.splitlines()[0] if text else ""
            match = re.search(r"source:\s*(https?://[^\s>]+)", first_line)
            if match:
                source_url = match.group(1)
            haystack = text.lower()
            score = sum(1.0 for kw in keywords if kw in haystack) if keywords else 0.5
            if score <= 0 and keywords:
                continue
            scored.append(
                (
                    score,
                    {
                        "chunk_id": path.stem,
                        "source_url": source_url,
                        "score": score,
                        "text": text[:1200],
                    },
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:k]]

    return [
        {
            "chunk_id": "mock-1",
            "source_url": "https://internal.example.com/docs/mock",
            "score": 0.5,
            "text": f"Mock local result for: {query}",
        }
    ]


def search_local_docs(
    query: str,
    k: int = 5,
    table: str = "docs",
    domain: str | None = None,
) -> list[dict]:
    if os.getenv("POSTGRES_DSN", "").strip():
        try:
            return _postgres_search(query, k, table)
        except Exception:
            pass
    return _filesystem_search(query, k, table, domain)
