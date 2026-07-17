"""Triager agent — classifies incoming tickets by category and severity."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import yaml
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.llm import get_chat_model
from app.state import TicketState

_DATA_ROOT = Path(__file__).resolve().parents[2] / "data"


class TriageOutput(BaseModel):
    category: str
    severity: Literal["P1", "P2", "P3", "P4"]
    confidence: float
    rationale: str


def _load_taxonomy(domain: str) -> dict:
    path = _DATA_ROOT / domain / "taxonomy.yaml"
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _format_taxonomy(taxonomy: dict) -> str:
    names = [cat["name"] for cat in taxonomy["categories"]]
    lines = [", ".join(names)]
    for cat in taxonomy["categories"]:
        lines.append(f"- {cat['name']}: {cat['description']}")
    return "\n".join(lines)


def triager_node(state: TicketState) -> dict:
    domain = state["domain"]
    taxonomy = _load_taxonomy(domain)
    valid_categories = {cat["name"] for cat in taxonomy["categories"]}
    taxonomy_text = _format_taxonomy(taxonomy)
    ticket_text = json.dumps(state["raw"], ensure_ascii=False)

    # TODO: episodic memory examples
    system_prompt = (
        f"You are a {domain} triage analyst. "
        f"Available categories: {taxonomy_text}. "
        f"Given this ticket: {ticket_text}, choose the best category and severity. "
        "Provide a brief rationale. Be conservative on severity."
    )

    model = get_chat_model().with_structured_output(TriageOutput)
    out = model.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=ticket_text),
        ]
    )

    if out is None:
        return {
            "classification": {
                "category": "unknown",
                "confidence": 0.0,
                "rationale": "Structured output failed",
            },
            "severity": "P3",
            "step_log": state["step_log"]
            + ["Triager: structured output failed, defaulted to unknown/P3"],
        }

    category = out.category
    severity = out.severity
    if category not in valid_categories:
        category = "unknown"
        severity = "P3"

    return {
        "classification": {
            "category": category,
            "confidence": out.confidence,
            "rationale": out.rationale,
        },
        "severity": severity,
        "step_log": state["step_log"]
        + [f"Triager: {category} / {severity} (conf={out.confidence:.2f})"],
    }
