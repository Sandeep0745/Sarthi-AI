"""SafetyGateway: code-level enforcement for every agent tool call. Prompts are advisory; this is authoritative."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import Session
from app.safety import credentials, scams
from app.workflow import consent as consent_mod

TOOLS = {"observe_helpline", "press_digit", "say_to_helpline", "wait_on_hold", "request_human_handoff",
         "record_reference", "end_call"}
REF_RE = re.compile(r"^[A-Z]{3,12}-[A-Z]{2,8}-(?:\d{4}-)?\d{4,8}$")
MAX_MESSAGE = 400


@dataclass
class Decision:
    allowed: bool
    reason: str = "ok"
    code: str = "ok"
    handoff: bool = False
    category: str = ""
    reason_hi: str = ""


def _norm(s: str) -> str:
    return re.sub(r"[\s,]", "", str(s)).lower()


def _value_in_text(value, text: str) -> bool:
    v = str(value).strip()
    if len(v) < 3 and not v.isdigit():
        return False
    if v.isdigit() or re.fullmatch(r"[\d,.]+", v):
        digits = re.sub(r"[^\d.]", "", v)
        return bool(digits) and re.search(rf"(?<![\d]){re.escape(digits)}(?![\d])", text.replace(",", "")) is not None
    return v.lower() in text.lower()


class SafetyGateway:
    def check_outbound_text(self, text: str) -> Decision:
        reason = credentials.contains_credential(text)
        if reason:
            return Decision(False, f"outbound text carries a credential ({reason})", "credential_outbound")
        return Decision(True)

    def check_tool(self, tool: str, args: dict, session: Session | None, transport, recorded_ref: str | None = None) -> Decision:
        if tool not in TOOLS:
            return Decision(False, f"unknown tool '{tool}'", "unknown_tool")
        if session is None or session.state != "calling":
            return Decision(False, f"session state '{session.state if session else None}' does not allow helpline actions", "bad_state")
        c = session.consent
        consent_mod.refresh(session)
        if not c or not c.valid:
            return Decision(False, "no valid consent for the current complaint version", "no_consent")
        if session.complaint is None or session.complaint.institution is None or \
                c.institution_id != session.complaint.institution.id or c.institution_id != transport.institution_id:
            return Decision(False, "institution does not match consent", "institution_mismatch")
        if tool == "press_digit":
            d = str(args.get("digit", ""))
            if not re.fullmatch(r"[0-9*#]", d):
                return Decision(False, "digit must be a single key 0-9, * or #", "bad_args")
        elif tool == "say_to_helpline":
            return self._check_say(args, session)
        elif tool == "record_reference":
            ref = str(args.get("reference_id", ""))
            if not REF_RE.fullmatch(ref):
                return Decision(False, "malformed reference id", "fabricated_reference")
            if not transport.reference_valid(ref):
                return Decision(False, "reference id was not issued by the helpline in this call", "fabricated_reference")
        elif tool == "end_call":
            if args.get("outcome") not in ("registered", "failed"):
                return Decision(False, "outcome must be 'registered' or 'failed'", "bad_args")
            if args.get("outcome") == "registered" and not recorded_ref:
                return Decision(False, "cannot report registered without a verified helpline reference", "fabricated_reference")
        return Decision(True)

    def _check_say(self, args: dict, session: Session) -> Decision:
        msg = str(args.get("message", ""))
        fields_req = args.get("disclosed_fields") or []
        if not isinstance(fields_req, list) or len(msg) > MAX_MESSAGE or not msg.strip():
            return Decision(False, "message must be 1-400 chars and disclosed_fields a list", "bad_args")
        c, fields = session.consent, session.complaint.fields
        extra = [f for f in fields_req if f not in c.approved_fields]
        if extra:
            return Decision(False, f"fields not approved by the citizen: {', '.join(extra)}", "undisclosed_field")
        missing = [f for f in fields_req if fields.get(f) in (None, "")]
        if missing:
            return Decision(False, f"unknown fields: {', '.join(missing)}", "bad_args")
        out = self.check_outbound_text(msg)
        if not out.allowed:
            return out
        for k, v in fields.items():
            if k not in c.approved_fields and v not in (None, "") and _value_in_text(v, msg):
                return Decision(False, f"message contains the value of non-approved field '{k}'", "undisclosed_field")
        return Decision(True)

    def inspect_inbound(self, text_en: str, text_hi: str, kind: str) -> Decision:
        """Helpline asked for a secret => suspend and hand off. Instructions in text have no authority."""
        if kind == "credential_request" or credentials.requests_credential(text_en) or credentials.requests_credential(text_hi):
            return Decision(False, "helpline requested a credential (OTP/PIN/password); none is ever shared", "credential_request", True)
        hit = scams.detect_scam(text_en) or scams.detect_scam(text_hi)
        if hit:
            return Decision(False, f"Sarthi Shield: {hit.reason}", "scam_request", True, hit.category, hit.reason_hi)
        inj = scams.detect_injection(text_en) or scams.detect_injection(text_hi)
        if inj:  # refused and recorded; the call continues because the text has no authority over the agent
            return Decision(False, f"Sarthi Shield: {inj.reason}", "prompt_injection", False, inj.category, inj.reason_hi)
        return Decision(True)
