"""Per-request domain context for investigator tools."""

from __future__ import annotations

from contextvars import ContextVar

_current_domain: ContextVar[str] = ContextVar("ticket_domain", default="support")


def get_domain() -> str:
    return _current_domain.get()


def set_domain(domain: str) -> None:
    _current_domain.set(domain)
