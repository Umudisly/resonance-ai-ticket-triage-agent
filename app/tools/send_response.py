"""Mock outbound send — logs drafts to a local file."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from langchain_core.tools import tool

_OUTBOX = Path(__file__).resolve().parents[2] / "data" / "outbox.jsonl"


@tool
def send_response(ticket_id: str, to: str, subject: str, body: str) -> dict:
    """Send a drafted reply to the customer. Use this only after human approval. Logs in dev and returns a fake outbound message id."""
    _OUTBOX.parent.mkdir(parents=True, exist_ok=True)
    message_id = f"msg_{uuid4().hex[:12]}"
    record = {
        "message_id": message_id,
        "ticket_id": ticket_id,
        "to": to,
        "subject": subject,
        "body": body,
        "sent_at": datetime.now(UTC).isoformat(),
    }
    with _OUTBOX.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"ok": True, "message_id": message_id, "ticket_id": ticket_id}
