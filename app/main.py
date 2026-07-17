"""FastAPI entrypoint for the standalone ticket triage approval API."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.graph import build_graph

load_dotenv()

app = FastAPI(title="Monk Ticket Triage")

UI_DIR = Path(__file__).parent / "ui"
app.mount("/static", StaticFiles(directory=str(UI_DIR)), name="static")

_ticket_threads: set[str] = set()
_ingest_tasks: dict[str, asyncio.Future[Any]] = {}


class IngestRequest(BaseModel):
    ticket: dict[str, Any]
    domain: Literal["support", "it-helpdesk", "oncall"] = "support"


class ApproveRequest(BaseModel):
    action: Literal["approve", "edit", "reject"]
    edited_body: str | None = Field(default=None)


def _ticket_config(thread_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": thread_id}}


def _initial_ticket_state(ticket: dict[str, Any], domain: str) -> dict[str, Any]:
    return {
        "ticket_id": str(ticket.get("id") or ticket.get("ticket_id") or uuid4()),
        "raw": {
            "subject": ticket.get("subject", ""),
            "body": ticket.get("body", ""),
            "sender": ticket.get("sender", ""),
            "attachments": ticket.get("attachments", []),
        },
        "domain": domain,
        "classification": None,
        "severity": None,
        "findings": [],
        "draft": None,
        "approval": "pending",
        "sent": False,
        "step_log": [],
    }


def _run_ticket_graph(thread_id: str, ticket: dict[str, Any], domain: str) -> None:
    build_graph().invoke(_initial_ticket_state(ticket, domain), config=_ticket_config(thread_id))


def _pending_for_thread(thread_id: str) -> dict[str, Any] | None:
    snapshot = build_graph().get_state(_ticket_config(thread_id))
    for task in snapshot.tasks:
        for item in task.interrupts:
            return {"thread_id": thread_id, "payload": item.value}
    return None


@app.get("/")
async def index():
    return FileResponse(UI_DIR / "approval.html")


@app.get("/approval")
async def approval_page():
    return FileResponse(UI_DIR / "approval.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/ingest")
async def ingest_ticket(req: IngestRequest):
    thread_id = str(uuid4())
    _ticket_threads.add(thread_id)
    future = asyncio.get_running_loop().run_in_executor(
        None,
        _run_ticket_graph,
        thread_id,
        req.ticket,
        req.domain,
    )
    _ingest_tasks[thread_id] = future
    return {"thread_id": thread_id, "status": "started"}


@app.get("/pending")
async def list_pending():
    pending: list[dict[str, Any]] = []
    for thread_id in list(_ticket_threads):
        item = await asyncio.to_thread(_pending_for_thread, thread_id)
        if item is not None:
            pending.append(item)
    return pending


@app.post("/approve/{thread_id}")
async def approve_ticket(thread_id: str, req: ApproveRequest):
    if thread_id not in _ticket_threads:
        raise HTTPException(status_code=404, detail="Unknown thread_id")
    if await asyncio.to_thread(_pending_for_thread, thread_id) is None:
        raise HTTPException(status_code=409, detail="No pending HITL interrupt for thread")

    payload = {"action": req.action, "edited_body": req.edited_body}

    def _resume() -> dict[str, Any]:
        return build_graph().invoke(
            Command(resume=payload),
            config=_ticket_config(thread_id),
        )

    result = await asyncio.to_thread(_resume)
    return {
        "thread_id": thread_id,
        "approval": result.get("approval"),
        "sent": result.get("sent", False),
        "step_log": result.get("step_log", []),
    }
