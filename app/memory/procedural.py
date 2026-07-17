"""Procedural memory — versioned responder style prompts on disk."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

_PROMPTS_DIR = Path(__file__).resolve().parents[2] / "data" / "prompts"

_DEFAULT_PROMPT = (
    "You are a courteous customer-support responder. Write clear, empathetic replies in plain "
    "language. Reference investigation findings when helpful. Never promise refunds, credits, "
    "or deadlines unless explicitly authorised. Recommend escalation when unsure."
)


def _prompt_path(domain: str) -> Path:
    return _PROMPTS_DIR / f"responder_{domain}.json"


def _load_file(domain: str) -> dict:
    path = _prompt_path(domain)
    if not path.is_file():
        return {
            "latest": 1,
            "versions": [
                {
                    "version": 1,
                    "created_at": datetime.now(UTC).isoformat(),
                    "prompt": _DEFAULT_PROMPT,
                }
            ],
        }
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _save_file(domain: str, data: dict) -> None:
    path = _prompt_path(domain)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def get_responder_prompt(domain: str, version: str = "latest") -> str:
    data = _load_file(domain)
    target = data.get("latest") if version == "latest" else version
    for entry in data.get("versions", []):
        if entry.get("version") == target or str(entry.get("version")) == str(target):
            return str(entry["prompt"])
    versions = data.get("versions") or []
    if versions:
        return str(versions[-1]["prompt"])
    return _DEFAULT_PROMPT


def set_responder_prompt(domain: str, prompt: str) -> int:
    data = _load_file(domain)
    versions = list(data.get("versions") or [])
    next_version = int(data.get("latest") or 0) + 1
    versions.append(
        {
            "version": next_version,
            "created_at": datetime.now(UTC).isoformat(),
            "prompt": prompt,
        }
    )
    data["versions"] = versions
    data["latest"] = next_version
    _save_file(domain, data)
    return next_version
