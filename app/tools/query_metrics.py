"""Query mock service metrics for investigation."""

from __future__ import annotations

from langchain_core.tools import tool

from app.tools._data import domain_data_path, load_json_file
from app.tools._domain import get_domain


@tool
def query_metrics(service: str, metric: str, since: str = "1h") -> dict:
    """Fetch a metric snapshot for a service. Use this when you need to know whether errors, latency, or throughput are abnormal."""
    _ = since  # mock snapshots are point-in-time; since is accepted for API compatibility
    domain = get_domain()
    path = domain_data_path(domain, "mock_metrics.json")
    all_metrics = load_json_file(path)
    service_metrics = all_metrics.get(service, {})
    snapshot = service_metrics.get(metric)
    if snapshot is None:
        return {
            "service": service,
            "metric": metric,
            "current": 0.0,
            "avg": 0.0,
            "p95": 0.0,
            "trend": "unknown",
        }
    return {
        "service": service,
        "metric": metric,
        "current": snapshot["current"],
        "avg": snapshot["avg"],
        "p95": snapshot["p95"],
        "trend": snapshot["trend"],
    }
