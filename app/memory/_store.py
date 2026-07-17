"""LangGraph BaseStore helpers shared by Project 1 recall/extract and Project 2 semantic memory."""

from __future__ import annotations

import os
from typing import Any, Literal
from uuid import uuid4

_store_holder: list[Any] = []


def get_memory_store():
    """Return a process-wide memory store (InMemoryStore or PostgresStore)."""
    if _store_holder:
        return _store_holder[0]

    mode = (os.getenv("MONK_MEMORY") or "memory").strip().lower()
    if mode == "postgres":
        dsn = (os.getenv("POSTGRES_DSN") or "").strip()
        if not dsn:
            raise ValueError("POSTGRES_DSN must be set when MONK_MEMORY=postgres")
        from langgraph.store.postgres import PostgresStore

        ctx = PostgresStore.from_conn_string(dsn)
        store = ctx.__enter__()
        store.setup()
        _store_holder.append(store)
        return store

    from langgraph.store.memory import InMemoryStore

    store = InMemoryStore()
    _store_holder.append(store)
    return store


def user_namespace(user_id: str) -> tuple[str, ...]:
    safe_id = user_id.replace("@", "_at_").replace(".", "_")
    return ("users", safe_id)


def recall(store, namespace: tuple[str, ...], query: str, k: int = 3) -> list[dict]:
    """Search for memories. Each item has key, value (dict), score."""
    items = store.search(namespace, query=query, limit=k)
    return [{"key": item.key, "value": dict(item.value), "score": item.score} for item in items]


def remember(
    store,
    namespace: tuple[str, ...],
    content: str,
    kind: Literal["preference", "fact"],
) -> str:
    """Write a memory; auto-generates a key. Returns the key."""
    key = str(uuid4())
    store.put(namespace, key, {"content": content, "kind": kind})
    return key


def format_memories_for_prompt(memories: list[dict]) -> str:
    if not memories:
        return ""
    lines = [
        f"- [{m['value'].get('kind', 'fact')}] {m['value'].get('content', '')}" for m in memories
    ]
    return "Memories:\n" + "\n".join(lines)


def format_writer_memories(memories: list[dict]) -> str:
    """Split recalled memories into format preferences vs contextual facts for the writer."""
    if not memories:
        return ""
    prefs = [
        m["value"]["content"]
        for m in memories
        if m["value"].get("kind") == "preference" and m["value"].get("content")
    ]
    facts = [
        m["value"]["content"]
        for m in memories
        if m["value"].get("kind") == "fact" and m["value"].get("content")
    ]
    parts: list[str] = []
    if prefs:
        parts.append(
            "User format preferences (MUST shape report structure and style):\n"
            + "\n".join(f"- {p}" for p in prefs)
        )
    if facts:
        parts.append(
            "Known user facts (context only — do not cite as sources):\n"
            + "\n".join(f"- {f}" for f in facts)
        )
    return "\n\n".join(parts)
