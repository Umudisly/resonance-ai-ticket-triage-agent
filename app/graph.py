"""LangGraph ticket triage — supervisor routes triager / investigator / responder / hitl / send."""

from __future__ import annotations

import sqlite3
from functools import lru_cache

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from app.agents.investigator import investigator_node
from app.agents.responder import responder_node
from app.agents.send import send_node
from app.agents.supervisor import supervisor_node
from app.agents.triager import triager_node
from app.hitl import hitl_node
from app.state import TicketState

_checkpointer_holders: list[object] = []

WORKERS = ("triager", "investigator", "responder", "hitl", "send")


def _route_supervisor(state: TicketState) -> str:
    return supervisor_node(state)["next"]


def _build_state_graph() -> StateGraph:
    graph = StateGraph(TicketState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("triager", triager_node)
    graph.add_node("investigator", investigator_node)
    graph.add_node("responder", responder_node)
    graph.add_node("hitl", hitl_node)
    graph.add_node("send", send_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        _route_supervisor,
        {name: name for name in WORKERS} | {"END": END},
    )
    for worker in WORKERS:
        graph.add_edge(worker, "supervisor")
    return graph


def build_graph_with_backends(saver, store=None):
    """Compile the ticket graph with injected checkpointer / store (prod entrypoints)."""
    if store is not None:
        from app.memory._store import _store_holder

        if not _store_holder:
            _store_holder.append(store)
    return _build_state_graph().compile(checkpointer=saver, store=store)


@lru_cache(maxsize=1)
def build_graph():
    """Dev-mode graph with a local SqliteSaver checkpointer."""
    conn = sqlite3.connect("ticket_checkpoints.sqlite", check_same_thread=False)
    saver = SqliteSaver(conn)
    _checkpointer_holders.append(conn)
    return build_graph_with_backends(saver=saver, store=None)


def _sample_ticket() -> TicketState:
    return {
        "ticket_id": "T-1001",
        "raw": {
            "subject": "Cannot log in after password reset",
            "body": "I reset my password but still get 'invalid credentials'.",
            "sender": "user@example.com",
            "attachments": [],
        },
        "domain": "support",
        "classification": None,
        "severity": None,
        "findings": [],
        "draft": None,
        "approval": "pending",
        "sent": False,
        "step_log": [],
    }


if __name__ == "__main__":
    app = build_graph()
    thread_id = "ticket-demo-hitl"
    config = {"configurable": {"thread_id": thread_id}}
    print("Ticket triage HITL demo\n" + "=" * 40)
    app.invoke(_sample_ticket(), config=config)
    snap = app.get_state(config)
    pending = [i.value for t in snap.tasks for i in t.interrupts]
    print(f"Paused for HITL. interrupts={len(pending)}")
    if pending:
        draft = (pending[0] or {}).get("draft") or {}
        print(f"  draft subject: {draft.get('subject')}")
    print("Resuming with approve...")
    final = app.invoke(Command(resume={"action": "approve", "edited_body": None}), config=config)
    print("=" * 40)
    print(f"Done. approval={final['approval']} sent={final['sent']} steps={len(final['step_log'])}")
    for line in final["step_log"]:
        print(f"  {line}")
