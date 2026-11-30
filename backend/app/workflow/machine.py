"""Authoritative session state machine."""
from __future__ import annotations

from app.models import Session

ALLOWED: dict[str, set[str]] = {
    "intake": {"clarifying", "confirming", "cancelled"},
    "clarifying": {"clarifying", "confirming", "cancelled"},
    "confirming": {"clarifying", "confirming", "consented", "cancelled"},
    "consented": {"confirming", "clarifying", "calling", "registered", "cancelled"},  # registered: duplicate of an existing complaint
    "calling": {"registered", "failed", "suspended_handoff", "cancelled"},
    "suspended_handoff": {"calling", "failed", "cancelled"},
    "registered": set(),
    "failed": {"calling", "registered"},  # retry with the same valid consent
    "cancelled": set(),
}
TERMINAL = {"registered", "failed", "cancelled"}
EDITABLE = {"intake", "clarifying", "confirming", "consented"}


class IllegalTransition(Exception):
    pass


def transition(session: Session, new: str) -> None:
    if new not in ALLOWED.get(session.state, set()):
        raise IllegalTransition(f"{session.state} -> {new}")
    session.state = new  # type: ignore[assignment]


def can_transition(session: Session, new: str) -> bool:
    return new in ALLOWED.get(session.state, set())
