"""Shared helpers for domain-scoped mock data files."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"


def domain_data_path(domain: str, filename: str) -> Path:
    return DATA_ROOT / domain / filename


def parse_since(since: str) -> timedelta:
    match = re.fullmatch(r"(\d+)\s*([smhd])", since.strip().lower())
    if not match:
        return timedelta(hours=1)
    amount, unit = int(match.group(1)), match.group(2)
    if unit == "s":
        return timedelta(seconds=amount)
    if unit == "m":
        return timedelta(minutes=amount)
    if unit == "h":
        return timedelta(hours=amount)
    return timedelta(days=amount)


def filter_entries_by_since(entries: list[dict], since: str) -> list[dict]:
    if not entries:
        return []
    delta = parse_since(since)
    parsed: list[tuple[dict, datetime]] = []
    for entry in entries:
        ts_raw = entry.get("timestamp", "")
        if not ts_raw:
            continue
        ts = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
        parsed.append((entry, ts))
    if not parsed:
        return entries
    latest = max(ts for _, ts in parsed)
    cutoff = latest - delta
    return [entry for entry, ts in parsed if ts >= cutoff]


def load_json_file(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)
