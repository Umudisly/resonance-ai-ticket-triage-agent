"""Send node — delivers an approved or edited draft."""

from __future__ import annotations

from app.state import TicketState
from app.tools.send_response import send_response


def send_node(state: TicketState) -> dict:
    if state["approval"] not in ("approved", "edited"):
        raise AssertionError(
            f"send_node refused: approval={state['approval']!r} (need approved|edited)"
        )
    if state["sent"]:
        raise AssertionError("send_node refused: already sent")

    draft = state["draft"] or {}
    result = send_response.invoke(
        {
            "ticket_id": state["ticket_id"],
            "to": state["raw"].get("sender", ""),
            "subject": draft.get("subject", ""),
            "body": draft.get("body", ""),
        }
    )
    message_id = result.get("message_id", "unknown")
    return {
        "sent": True,
        "step_log": state["step_log"] + [f"Send: response sent (message_id={message_id})"],
    }
