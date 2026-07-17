"""Query mock service logs for investigation."""

from __future__ import annotations

from langchain_core.tools import tool

from app.tools._data import domain_data_path, filter_entries_by_since, load_json_file
from app.tools._domain import get_domain


@tool
def query_logs(service: str, since: str = "1h") -> list[dict]:
    """Fetch recent log lines for a service. Use this when you need error messages or request traces from a specific backend service."""
    domain = get_domain()
    path = domain_data_path(domain, "mock_logs.json")
    all_logs = load_json_file(path)
    entries = all_logs.get(service, [])
    return filter_entries_by_since(entries, since)
