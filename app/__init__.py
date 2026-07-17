"""Monk Technologies ticket triage application package."""

from __future__ import annotations

from pathlib import Path

try:
    from dotenv import load_dotenv

    _project_root = Path(__file__).resolve().parent.parent
    _env = _project_root / ".env"
    if _env.exists():
        load_dotenv(_env, override=False)
except Exception:
    pass
