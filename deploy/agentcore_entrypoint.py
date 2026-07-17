"""Bedrock AgentCore entrypoint for monk-ticket-triage."""
from __future__ import annotations

import os
from typing import Any
from uuid import uuid4

from bedrock_agentcore import BedrockAgentCoreApp
from langgraph.checkpoint.memory import MemorySaver

from app.graph import build_graph_with_backends

app = BedrockAgentCoreApp()


def _build_graph():
    dsn = (os.environ.get("POSTGRES_DSN") or "").strip()
    store = None
    if dsn and "cloudsql" not in dsn and dsn.startswith("postgresql"):
        try:
            from langgraph.store.postgres import PostgresStore

            store_cm = PostgresStore.from_conn_string(dsn)
            store = store_cm.__enter__()
            store.setup()
        except Exception:
            store = None
    # MemorySaver supports async astream_events (SqliteSaver does not).
    return build_graph_with_backends(saver=MemorySaver(), store=store)


def _to_ticket_state(payload: dict[str, Any]) -> dict[str, Any]:
    if "ticket_id" in payload and "raw" in payload:
        return payload
    prompt = str(payload.get("prompt") or payload.get("input") or "smoke test")
    return {
        "ticket_id": str(payload.get("ticket_id") or uuid4()),
        "raw": {
            "subject": prompt[:80],
            "body": prompt,
            "sender": payload.get("sender", "agentcore@example.com"),
            "attachments": [],
        },
        "domain": payload.get("domain", "support"),
        "classification": None,
        "severity": None,
        "findings": [],
        "draft": None,
        "approval": "pending",
        "sent": False,
        "step_log": [],
    }


@app.entrypoint
async def handler(payload, context):
    graph = _build_graph()
    ticket = _to_ticket_state(payload if isinstance(payload, dict) else {"prompt": str(payload)})
    config = {
        "configurable": {
            "thread_id": getattr(context, "session_id", None) or ticket["ticket_id"],
        }
    }
    async for event in graph.astream_events(ticket, config=config, version="v2"):
        yield {
            "event": event.get("event"),
            "name": event.get("name"),
            "run_id": event.get("run_id"),
        }


if __name__ == "__main__":
    app.run()
