"""Fetch a user's recent ticket history."""

from __future__ import annotations

import json

from langchain_core.tools import tool

from app.tools._data import domain_data_path
from app.tools._domain import get_domain


@tool
def get_ticket_history(user_id: str, k: int = 5) -> list[dict]:
    """Fetch recent tickets filed by a user. Use this when prior incidents may explain the current issue."""
    domain = get_domain()
    path = domain_data_path(domain, "historical_tickets.jsonl")
    if not path.is_file():
        return []

    matches: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            sender = row.get("sender") or row.get("user_id") or ""
            if sender == user_id:
                matches.append(row)
    return matches[-k:]
