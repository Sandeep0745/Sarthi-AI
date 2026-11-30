"""Pydantic models mirroring context/api_contract.md."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Language = Literal["hi", "en", "pa", "mr", "bn", "gu", "ta", "te", "kn", "ml", "or", "as"]  # app/i18n LOCALES
Category = Literal["upi_failed_merchant", "upi_failed_p2p", "electricity_bill_high", "unknown"]
SessionState = Literal["intake", "clarifying", "confirming", "consented", "calling", "suspended_handoff",
                       "registered", "failed", "cancelled"]


class Institution(BaseModel):
    id: str
    name: str
    simulated: bool = True


class ComplaintDraft(BaseModel):
    category: Category = "unknown"
    institution: Institution | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    summary_hi: str = ""
    summary_en: str = ""


class Consent(BaseModel):
    id: str
    complaint_version: int
    institution_id: str
    approved_fields: list[str]
    permitted_actions: list[str]
    granted_at: str
    revoked_at: str | None = None
    valid: bool = True
    preview_digest: str | None = None  # the consent preview the citizen saw and approved
    via: str = "button"  # button | voice


class Prompt(BaseModel):
    text: str
    language: Language
    audio_url: str | None = None
    speak: str | None = None  # what to say aloud when it differs from the text shown (e.g. digit-by-digit references)
    kind: Literal["question", "readback", "consent", "info", "outcome", "error"] = "info"


class Session(BaseModel):
    id: str
    language: Language
    mode: str
    state: SessionState = "intake"
    complaint: ComplaintDraft | None = None
    complaint_version: int = 0
    consent: Consent | None = None
    missing_fields: list[str] = Field(default_factory=list)
    last_prompt: Prompt | None = None
    complaint_id: str | None = None
    created_at: str
    # set when a call was interrupted: {status: recovered|not_registered|uncertain, run_id, reference_id?, checked_at}
    recovery: dict | None = None
    # internal (still serialised; harmless)
    clarification_turns: int = 0
    expecting: str | None = None


class AgentEvent(BaseModel):
    seq: int
    ts: str
    type: str
    actor: str
    text: str
    text_hi: str | None = None
    data: dict[str, Any] | None = None
    audio_url: str | None = None
    simulated: bool = True


class ProviderError(Exception):
    """A live provider (Claude / ElevenLabs) failed. Never swallowed into scripted success."""

    def __init__(self, provider: str, message: str, status: int = 502):
        super().__init__(message)
        self.provider, self.message, self.status = provider, message, status
