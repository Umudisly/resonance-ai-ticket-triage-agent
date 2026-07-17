"""Supervisor routing — pure logic, no LLM."""

from __future__ import annotations

from typing import Literal

from app.state import TicketState

Route = Literal["triager", "investigator", "responder", "hitl", "send", "END"]


def supervisor_node(state: TicketState) -> dict:
    next_node: Route
    if state["classification"] is None:
        next_node = "triager"
    elif state["findings"] == []:
        next_node = "investigator"
    elif state["draft"] is None:
        next_node = "responder"
    elif state["approval"] == "pending":
        next_node = "hitl"
    elif state["approval"] in ("approved", "edited") and not state["sent"]:
        next_node = "send"
    else:
        next_node = "END"
    return {"next": next_node}
