"""Per-user semantic memory via LangGraph Store."""

from __future__ import annotations

from app.memory._store import get_memory_store, recall, remember, user_namespace


def recall_user(user_id: str, k: int = 3, query: str = "") -> list[dict]:
    """Return up to k memories for a user, optionally ranked by query relevance."""
    store = get_memory_store()
    namespace = user_namespace(user_id)
    search_query = query or user_id
    return recall(store, namespace, search_query, k=k)


def remember_user(user_id: str, content: str) -> str:
    """Store a stable fact about the user. Returns the memory key."""
    store = get_memory_store()
    return remember(store, user_namespace(user_id), content, kind="fact")
