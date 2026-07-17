"""Human-in-the-loop gate for ticket triage drafts."""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt

from app.state import TicketState


def hitl_node(state: TicketState) -> dict:
    payload: dict[str, Any] = interrupt(
        {
            "draft": state["draft"],
            "classification": state["classification"],
            "severity": state["severity"],
            "findings": state["findings"],
            "raw": state["raw"],
        }
    )

    action = payload.get("action", "reject")
    edited_body = payload.get("edited_body")
    draft = dict(state["draft"] or {})
    step_log = list(state["step_log"])

    if action == "approve":
        approval = "approved"
        step_log.append("HITL: approved")
    elif action == "edit":
        approval = "edited"
        if edited_body is not None:
            draft["body"] = edited_body
        step_log.append("HITL: edited and approved")
    else:
        approval = "rejected"
        step_log.append("HITL: rejected")

    return {
        "draft": draft,
        "approval": approval,
        "step_log": step_log,
    }
