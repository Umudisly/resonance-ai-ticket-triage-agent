"""Responder agent — drafts customer-facing replies using three memory layers."""

from __future__ import annotations

import json
import re
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.llm import get_chat_model
from app.memory.episodic import similar_past_cases
from app.memory.procedural import get_responder_prompt
from app.memory.semantic import recall_user
from app.state import TicketState

ESCALATION_KEYWORDS = (
    "refund",
    "credit",
    "guarantee",
    "tomorrow",
    "by eod",
    "by end of day",
)
PII_PATTERNS: tuple[tuple[str, str], ...] = (
    ("email", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ("phone", r"(?:(?:\+?\d{1,3}[-.\s])?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})"),
    ("credit_card", r"\b(?:\d[ -]*?){13,19}\b"),
)


class ResponderOutput(BaseModel):
    subject: str
    body: str
    recommended_action: Literal["send", "escalate"]
    confidence: float
    risk_flags: list[str] = Field(default_factory=list)


def _format_episodic_examples(cases: list[dict]) -> str:
    if not cases:
        return ""
    blocks: list[str] = []
    for idx, case in enumerate(cases, start=1):
        blocks.append(
            f"Example {idx}:\n"
            f"Ticket: {case.get('ticket_text', '')}\n"
            f"Resolution: {case.get('resolution_text', '')}"
        )
    return "Similar past cases:\n" + "\n\n".join(blocks)


def _format_semantic_memories(memories: list[dict]) -> str:
    if not memories:
        return "What we know about this user:\n- (no prior memories)"
    lines = [
        f"- {m['value'].get('content', '')}" for m in memories if m.get("value", {}).get("content")
    ]
    return "What we know about this user:\n" + (
        "\n".join(lines) if lines else "- (no prior memories)"
    )


def _apply_escalation_rules(output: ResponderOutput) -> ResponderOutput:
    flags = list(output.risk_flags)
    action = output.recommended_action
    body_low = output.body.lower()

    if output.confidence < 0.6:
        flags.append("low_confidence")
        action = "escalate"

    for keyword in ESCALATION_KEYWORDS:
        if keyword in body_low:
            flags.append(f"keyword:{keyword}")
            action = "escalate"

    for name, pattern in PII_PATTERNS:
        if re.search(pattern, output.body):
            flags.append(f"pii:{name}")
            action = "escalate"

    deduped: list[str] = []
    seen: set[str] = set()
    for flag in flags:
        if flag not in seen:
            seen.add(flag)
            deduped.append(flag)

    return output.model_copy(update={"recommended_action": action, "risk_flags": deduped})


def responder_node(state: TicketState) -> dict:
    domain = state["domain"]
    sender = state["raw"].get("sender", "")
    ticket_body = state["raw"].get("body", "")

    style_prompt = get_responder_prompt(domain)
    episodic = similar_past_cases(ticket_body, domain, k=3)
    semantic = recall_user(sender, k=3, query=ticket_body)

    ticket_payload = {
        "raw": state["raw"],
        "classification": state["classification"],
        "severity": state["severity"],
        "findings": state["findings"],
    }
    human_parts = [
        _format_episodic_examples(episodic),
        _format_semantic_memories(semantic),
        "Current ticket and investigation context:",
        json.dumps(ticket_payload, ensure_ascii=False),
    ]
    human_content = "\n\n".join(part for part in human_parts if part)

    model = get_chat_model().with_structured_output(ResponderOutput)
    result = model.invoke(
        [
            SystemMessage(content=style_prompt),
            HumanMessage(content=human_content),
        ]
    )

    if result is None:
        fallback = ResponderOutput(
            subject=f"Re: {state['raw'].get('subject', 'your request')}",
            body=(
                "Hello,\n\nThank you for contacting support. We are reviewing your ticket "
                "and will follow up shortly.\n\nBest regards,\nMonk Support"
            ),
            recommended_action="escalate",
            confidence=0.0,
            risk_flags=["structured_output_failed"],
        )
        output = _apply_escalation_rules(fallback)
    else:
        output = _apply_escalation_rules(result)

    step_log = state["step_log"] + [
        f"Responder: drafted reply ({output.recommended_action}, conf={output.confidence:.2f})"
    ]
    if output.risk_flags:
        step_log.append(f"Responder: risk_flags={output.risk_flags}")

    return {
        "draft": output.model_dump(),
        "approval": "pending",
        "step_log": step_log,
    }
