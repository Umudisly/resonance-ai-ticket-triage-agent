"""Investigator agent — gathers evidence via logs, metrics, runbooks, and history."""

from __future__ import annotations

import json
import re

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage

from app.llm import extract_text_content, get_chat_model
from app.state import TicketState
from app.tools._domain import set_domain
from app.tools.get_ticket_history import get_ticket_history
from app.tools.query_logs import query_logs
from app.tools.query_metrics import query_metrics
from app.tools.search_runbooks import search_runbooks

MAX_TOOL_CALLS = 8

SYSTEM_PROMPT = (
    "You are an investigator. Given a classified ticket, gather enough context to write "
    "an informed response. Use tools to fetch logs, metrics, runbooks, and the user's "
    "ticket history. Stop calling tools when you can clearly explain what happened and "
    "what should be done. Budget: 8 tool calls max."
)

SUMMARY_PROMPT = (
    "Summarise your investigation as a JSON array only. Each item must have exactly these "
    'keys: "claim", "source", "tool". Return ONLY the JSON array, no markdown fences.'
)

TOOLS = [query_logs, query_metrics, search_runbooks, get_ticket_history]
TOOL_BY_NAME = {tool.name: tool for tool in TOOLS}


def _truncate_args(args: dict) -> str:
    return str(args)[:60]


def _parse_findings(text: str) -> list[dict]:
    if not text.strip():
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\[.*\]", text, re.DOTALL)
        if not match:
            return []
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            return []
    if not isinstance(data, list):
        return []
    findings: list[dict] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        claim = str(item.get("claim", "")).strip()
        if not claim:
            continue
        findings.append(
            {
                "claim": claim,
                "source": str(item.get("source", "")),
                "tool": str(item.get("tool", "")),
            }
        )
    return findings


def _fallback_findings(messages: list[BaseMessage]) -> list[dict]:
    findings: list[dict] = []
    for message in messages:
        if not isinstance(message, ToolMessage):
            continue
        content = (
            message.content if isinstance(message.content, str) else json.dumps(message.content)
        )
        tool_name = message.name or "unknown"
        snippet = content[:240].replace("\n", " ")
        findings.append(
            {
                "claim": f"Tool {tool_name} returned relevant context.",
                "source": snippet,
                "tool": tool_name,
            }
        )
    return findings[:5]


def investigator_node(state: TicketState) -> dict:
    set_domain(state["domain"])
    step_log = list(state["step_log"])
    ticket_summary = json.dumps(
        {
            "ticket_id": state["ticket_id"],
            "raw": state["raw"],
            "classification": state["classification"],
            "severity": state["severity"],
        },
        ensure_ascii=False,
    )

    model = get_chat_model().bind_tools(TOOLS)
    messages: list[BaseMessage] = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=ticket_summary),
    ]
    tool_calls_used = 0

    for _ in range(MAX_TOOL_CALLS + 1):
        ai_msg = model.invoke(messages)
        messages.append(ai_msg)
        if not ai_msg.tool_calls:
            break

        for call in ai_msg.tool_calls:
            if tool_calls_used >= MAX_TOOL_CALLS:
                break
            tool_calls_used += 1
            tool_name = call["name"]
            args = call["args"]
            step_log.append(f"Investigator: {tool_name}({_truncate_args(args)})")

            if tool_name not in TOOL_BY_NAME:
                messages.append(
                    ToolMessage(
                        content=f"Error: unknown tool '{tool_name}'",
                        tool_call_id=call["id"],
                        name=tool_name,
                    )
                )
                continue

            result = TOOL_BY_NAME[tool_name].invoke(args)
            messages.append(
                ToolMessage(
                    content=json.dumps(result, ensure_ascii=False),
                    tool_call_id=call["id"],
                    name=tool_name,
                )
            )

        if tool_calls_used >= MAX_TOOL_CALLS:
            break

    messages.append(HumanMessage(content=SUMMARY_PROMPT))
    summary_msg = get_chat_model().invoke(messages)
    messages.append(summary_msg)
    findings = _parse_findings(extract_text_content(summary_msg.content))
    if not findings:
        findings = _fallback_findings(messages)
        if findings:
            step_log.append("Investigator: used fallback findings from tool results")

    step_log.append(f"Investigator: {len(findings)} finding(s)")
    return {"findings": findings, "step_log": step_log}
