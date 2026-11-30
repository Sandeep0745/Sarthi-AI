"""Application service: sessions, extraction/clarification, consent, calls, complaints."""
from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from datetime import date, datetime, timedelta, timezone

from app.agent.claude_nav import ClaudeNavigator
from app.agent.heuristic import FixedPathBaseline, HeuristicNavigator
from app.agent.tools import CallContext, ToolExecutor
from app.config import Settings
from app.db import Database, dumps

DEFAULT_OWNER = "anonymous-default"  # requests without an owner token (API clients, tests); browsers always send one
from app.events import EventBus
from app.extraction import RuleExtractor
from app.extraction.claude_ext import ClaudeExtractor
from app.extraction import clarifier
from app.models import ComplaintDraft, Consent, ProviderError, Prompt, Session
from app.receipts.receipt import build_escalation
from app.rules import engine as rules_engine
from app.safety.gateway import SafetyGateway
from app.hi import STATE_HI, STATUS_HI, err_hi, inst_hi
from app.safety.redact import redact, redact_credentials
from app.simulator.engine import InProcessTransport, VARIANTS
from app.simulator.http_transport import HttpTransport, testline_references
import httpx
from app.util import new_id, now_iso, spoken_reference
from app.i18n import en_base, is_supported, regional
from app.i18n.messages import has as has_msg, t as msg
from app.voice.elevenlabs import ALLOWED_MIME, VoiceService
from app.workflow import consent as consent_mod
from app.workflow.machine import EDITABLE, IllegalTransition, can_transition, transition


class ServiceError(Exception):
    def __init__(self, status: int, error: str, message: str = "", **extra):
        super().__init__(message or error)
        self.status, self.error, self.message, self.extra = status, error, message or error, extra


class DbLedger:
    def __init__(self, db: Database):
        self.db = db

    def add(self, reference_id, call_id, scenario):
        self.db.execute("INSERT OR IGNORE INTO sim_ledger VALUES(?,?,?,?)", (reference_id, call_id, scenario, now_iso()))

    def contains(self, reference_id, call_id):
        return self.db.one("SELECT 1 FROM sim_ledger WHERE reference_id=? AND call_id=?", (reference_id, call_id)) is not None


class CallHandle:
    def __init__(self, ctx, ex, transport, nav, run_id):
        self.ctx, self.ex, self.transport, self.nav, self.run_id = ctx, ex, transport, nav, run_id
        self.task: asyncio.Task | None = None
        self.variant = ""
        self.seed = 0


class Service:
    def __init__(self, settings: Settings, db: Database | None = None, claude_client_factory=None, voice_transport=None):
        self.s = settings
        self.db = db or Database(settings.db_path)
        self.bus = EventBus(self.db)
        self.gateway = SafetyGateway()
        self.voice = VoiceService(settings, self.db, voice_transport)
        self.ledger = DbLedger(self.db)
        self.claude_client_factory = claude_client_factory
        self.rule_extractor = RuleExtractor()
        self.calls: dict[str, CallHandle] = {}
        self.step_delay = float(os.environ.get("SARTHI_STEP_DELAY_S", "0.5"))
        self.test_hooks = os.environ.get("SARTHI_ENABLE_TEST_HOOKS") == "1"
        self.locks: dict[str, asyncio.Lock] = {}
        self.testline_client = None  # tests inject a client for backend/testline; otherwise HttpTransport makes its own
        self.reconcile_orphans()  # a restart mid-call must not leave a case stuck in 'calling'

    # ---- persistence -------------------------------------------------------
    def save(self, s: Session) -> None:
        consent_mod.refresh(s)
        self.db.execute("INSERT INTO sessions(id,data,updated_at) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
                        (s.id, s.model_dump_json(), now_iso()))

    def get_session(self, sid: str) -> Session:
        r = self.db.one("SELECT data FROM sessions WHERE id=?", (sid,))
        if not r:
            raise ServiceError(404, "session_not_found")
        s = Session.model_validate_json(r["data"])
        consent_mod.refresh(s)
        return s

    # ---- ownership ---------------------------------------------------------
    def owner_of(self, sid: str) -> str | None:
        r = self.db.one("SELECT owner FROM sessions WHERE id=?", (sid,))
        return r["owner"] if r else None

    def require_owner(self, sid: str, owner: str) -> None:
        """Another owner's session is indistinguishable from a missing one (404, not 403)."""
        if self.owner_of(sid) != owner:
            raise ServiceError(404, "session_not_found")

    def require_complaint_owner(self, cid: str, owner: str) -> None:
        r = self.db.one("SELECT owner FROM complaints WHERE id=?", (cid,))
        if not r or r["owner"] != owner:
            raise ServiceError(404, "complaint_not_found")

    def _live_session(self, sid: str) -> Session | None:
        try:
            return self.get_session(sid)
        except ServiceError:
            return None

    def _lock(self, sid: str) -> asyncio.Lock:
        return self.locks.setdefault(sid, asyncio.Lock())

    def _move(self, s: Session, new: str, text: str | None = None, text_hi: str | None = None) -> None:
        try:
            transition(s, new)
        except IllegalTransition as e:
            self.bus.emit(s.id, "safety", "gateway", f"Illegal state transition blocked: {e}", "अवैध स्थिति-परिवर्तन रोका गया।",
                          {"allowed": False, "code": "illegal_transition"})
            raise ServiceError(409, "illegal_transition", str(e))
        self.bus.emit(s.id, "state", "system", text or f"State: {new}", text_hi or (f"स्थिति: {STATE_HI.get(new, new)}" if not text else None),
                      {"state": new})

    # ---- health ------------------------------------------------------------
    def health(self) -> dict:
        s = self.s
        return {"status": "ok", "mode": s.default_mode,
                "providers": {"claude": {"live": s.claude_live, "model": s.model if s.claude_live else None, "auth": s.claude_auth},
                              "elevenlabs": {"live": s.voice_live, "stt_model": s.el_stt_model if s.voice_live else None,
                                             "tts_model": s.el_tts_model if s.voice_live else None,
                                             "attribution": "Voice by ElevenLabs" if s.voice_live else None}},
                # Recording, recognition and playback are separate capabilities; browser TTS proves nothing about input.
                "speech": {"server_stt": s.voice_live, "server_stt_provider": "elevenlabs" if s.voice_live else None,
                           "server_tts": s.voice_live, "accepted_audio": sorted(ALLOWED_MIME),
                           "browser_stt_accepted": True, "max_audio_seconds": 60},
                "budget": {"elevenlabs_chars_used": self.voice.chars_used(), "elevenlabs_chars_limit": s.el_budget}}

    # ---- sessions ----------------------------------------------------------
    def create_session(self, language: str, mode: str | None = None, owner: str = DEFAULT_OWNER) -> Session:
        mode = mode or self.s.default_mode
        if mode in ("live_ai", "full_voice") and not self.s.claude_live:
            raise ServiceError(400, "mode_unavailable", f"mode '{mode}' needs ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN")
        if mode == "full_voice" and not self.s.voice_live:
            raise ServiceError(400, "mode_unavailable", "mode 'full_voice' needs ELEVENLABS_API_KEY")
        s = Session(id=new_id("ses"), language=language, mode=mode, created_at=now_iso())
        s.last_prompt = Prompt(text=(msg("greeting", language) if regional(language) else "नमस्ते, मैं सारथी हूँ। बताइए आपकी क्या समस्या है?" if language == "hi"
                                     else "Hello, I am Sarthi. Tell me what went wrong."), language=language, kind="question")
        self.save(s)
        self.db.execute("UPDATE sessions SET owner=? WHERE id=?", (owner, s.id))
        self.bus.emit(s.id, "state", "system", "Session started", "सत्र शुरू हुआ", {"state": "intake", "mode": mode})
        return s

    def _extractor(self, s: Session):
        if s.mode in ("live_ai", "full_voice"):
            return ClaudeExtractor(self.s, self.claude_client_factory)
        return self.rule_extractor

    # ---- utterance ---------------------------------------------------------
    async def utterance(self, sid: str, text: str | None = None, audio: bytes | None = None, mime: str = "", today: date | None = None,
                        input_mode: str = "typed") -> dict:
        async with self._lock(sid):
            s = self.get_session(sid)
            stt_provider = "browser" if input_mode == "browser_stt" and audio is None else "none"
            if audio is not None:
                text = await self.voice.stt(audio, mime)
                stt_provider = "elevenlabs"
                if not text:
                    raise ServiceError(422, "empty_transcript", "Could not hear anything; please try again or type.")
            text = (text or "").strip()[:2000]
            if not text:
                raise ServiceError(422, "empty_utterance")
            shown = redact(text)
            safe = redact_credentials(text)  # credentials never reach extraction, storage or providers
            self.bus.emit(sid, "agent_action", "sarthi", f"Citizen said: {shown}", f"नागरिक ने कहा: {shown}", {"tool": "utterance", "transcript_redacted": shown != text, "stt_provider": stt_provider})
            if s.state in ("calling", "suspended_handoff"):
                return self._turn(s, shown, text, Prompt(text="A call is in progress. Please wait or revoke consent." if en_base(s.language)
                                                         else "कॉल चल रही है। कृपया प्रतीक्षा करें या सहमति वापस लें।", language=s.language, kind="info"), "rules", stt_provider)
            if s.state in ("registered", "failed", "cancelled"):
                return self._turn(s, shown, text, Prompt(text="This complaint is finished. Start a new session for another issue." if en_base(s.language)
                                                         else "यह शिकायत पूरी हो चुकी है। नई शिकायत के लिए नया सत्र शुरू करें।", language=s.language, kind="info"), "rules", stt_provider)
            ext = self._extractor(s)
            result = await self._extract(s, ext, safe, today)
            return await self._after_extract(s, result, text, shown, stt_provider)

    async def _extract(self, s: Session, ext, text: str, today: date | None) -> dict:
        try:
            return await ext.extract(text, s.expecting, today, s.complaint.category if s.complaint else None)
        except ProviderError as e:
            self.bus.emit(s.id, "error", "system", f"{e.provider} error: {e.message}", err_hi(f"{e.provider} error"), {"provider": e.provider})
            raise

    async def _after_extract(self, s: Session, result: dict, text: str, shown: str, stt_provider: str) -> dict:
        had_state = s.state
        # voice approval/denial never grants consent; it only guides the UI
        if had_state in ("confirming", "consented") and not result["fields"] and result["category"] in ("unknown", s.complaint.category):
            cmd = consent_mod.classify_voice_command(shown)
            if cmd == "repeat":
                p = s.last_prompt or Prompt(text=clarifier.readback(s.complaint, s.language), language=s.language, kind="readback")
                r = self._turn(s, shown, text, p, result["provider"], stt_provider)
                r["voice_intent"] = "repeat"
                return r
            if cmd == "stop":
                p = Prompt(text=msg("voice.stop", s.language) if regional(s.language) else "Okay, I have stopped. Tap the mic when you are ready." if en_base(s.language)
                           else "ठीक है, रुक गया। जब तैयार हों, माइक दबाइए।", language=s.language, kind="info")
                self.save(s)
                r = self._turn(s, shown, text, p, result["provider"], stt_provider)
                r["voice_intent"] = "stop"
                return r
            intent = consent_mod.classify_approval(shown)
            if intent == "approve":
                # "Yes, that is right" confirms the facts only. It opens the consent preview; it never grants consent.
                pv = consent_mod.preview(s) if s.state == "confirming" and not s.missing_fields else None
                p = Prompt(text=pv["spoken"], language=s.language, kind="consent") if pv else Prompt(
                    text="Please press the Approve button to confirm - voice alone cannot start the call." if en_base(s.language)
                    else "कृपया पुष्टि के लिए 'स्वीकृत करें' बटन दबाइए - सिर्फ़ आवाज़ से कॉल शुरू नहीं होगी।", language=s.language, kind="readback")
                self.save(s)
                r = self._turn(s, shown, text, p, result["provider"], stt_provider)
                r["voice_intent"] = "approve"
                if pv:
                    r["consent_preview"] = pv
                return r
            if intent == "deny":
                p = Prompt(text=msg("voice.deny", s.language) if regional(s.language) else "Okay, tell me what to change." if en_base(s.language) else "ठीक है, बताइए क्या बदलना है।", language=s.language, kind="question")
                s.last_prompt = p
                self.save(s)
                r = self._turn(s, shown, text, p, result["provider"], stt_provider)
                r["voice_intent"] = "deny"
                return r
            r_prompt = Prompt(text="I did not catch a change. Say what to correct, or press Approve." if en_base(s.language)
                              else "कोई बदलाव समझ नहीं आया। जो ठीक करना है बताइए, या 'स्वीकृत करें' दबाइए।", language=s.language, kind="question")
            self.save(s)
            r = self._turn(s, shown, text, r_prompt, result["provider"], stt_provider)
            r["voice_intent"] = "ambiguous"
            return r
        before = dict(s.complaint.fields) if s.complaint else {}
        changed, _ = clarifier.apply_extraction(s, result)
        if had_state in ("confirming", "consented") and changed:
            s.complaint_version += 1
            if s.consent and s.consent.revoked_at is None:
                consent_mod.revoke(s)
                self.bus.emit(s.id, "consent", "gateway", "Complaint changed after confirmation; consent invalidated. Please re-approve.",
                              "पुष्टि के बाद शिकायत बदली, इसलिए सहमति रद्द हो गई। कृपया दोबारा स्वीकृत करें।",
                              {"complaint_version": s.complaint_version, "valid": False})
        elif s.complaint_version == 0:
            s.complaint_version = 1
        prompt = self._next_prompt(s)
        if had_state in ("confirming", "consented") and changed and s.complaint:
            note = clarifier.change_note(before, s.complaint.fields, s.language)
            if note:
                prompt = Prompt(text=f"{note} {prompt.text}", language=prompt.language, kind=prompt.kind, audio_url=None)
        self.save(s)
        return self._turn(s, shown, text, prompt, result["provider"], stt_provider)

    def _next_prompt(self, s: Session) -> Prompt:
        lang = s.language
        if s.missing_fields:
            s.clarification_turns += 1
            if s.clarification_turns > self.s.max_clarifications:
                self._move(s, "cancelled", "Too many clarification turns; session ended.", "बहुत ज़्यादा सवाल-जवाब हो गए; सत्र समाप्त।")
                return Prompt(text="I could not collect enough details. Please start again." if en_base(lang) else
                              "पर्याप्त जानकारी नहीं मिल सकी। कृपया फिर से शुरू करें।", language=lang, kind="error")
            nxt = s.missing_fields[0]
            s.expecting = nxt.split("|")[0] if nxt != "category" else "category"
            if s.state != "clarifying":
                self._move(s, "clarifying")
            p = Prompt(text=clarifier.question(nxt, lang), language=lang, kind="question")
        else:
            s.expecting = None
            if s.state != "confirming":
                self._move(s, "confirming")
            text = clarifier.readback(s.complaint, lang)
            dup = self.find_duplicate(s)
            if dup:
                text = (f"You already have a similar complaint ({dup['reference_id']}); I will not call again. " if en_base(lang) else
                        f"आपकी ऐसी ही शिकायत ({dup['reference_id']}) पहले से दर्ज है; मैं दोबारा कॉल नहीं करूँगा। ") + text
            p = Prompt(text=text, language=lang, kind="readback")
        s.last_prompt = p
        return p

    def _turn(self, s: Session, shown: str, raw: str, prompt: Prompt, provider: str, stt: str) -> dict:
        s.last_prompt = prompt
        self.save(s)
        self.bus.emit(s.id, "agent_action", "sarthi", prompt.text, prompt.text if prompt.language == "hi" else None, {"tool": "prompt", "kind": prompt.kind})
        return {"session": s.model_dump(exclude={"clarification_turns", "expecting"}), "transcript": shown, "transcript_redacted": shown != raw,
                "prompt": prompt.model_dump(), "extraction_provider": provider, "stt_provider": stt}

    # ---- duplicates --------------------------------------------------------
    @staticmethod
    def dedupe_key(s: Session) -> str | None:
        c = s.complaint
        if not c or c.category == "unknown" or not c.institution:
            return None
        f = c.fields
        if f.get("upi_ref"):
            ident = f["upi_ref"]
        elif f.get("consumer_number") and f.get("bill_month"):
            ident = f"{f['consumer_number']}:{f['bill_month']}"
        elif c.category.startswith("upi") and f.get("amount_inr") and f.get("txn_date") and f.get("merchant_name"):
            ident = f"{f['amount_inr']}:{f['txn_date']}:{str(f['merchant_name']).lower()}"
        else:
            return None
        cat = "upi" if c.category.startswith("upi") else c.category
        return f"{cat}|{c.institution.id}|{ident}"

    def find_duplicate(self, s: Session) -> dict | None:
        k = self.dedupe_key(s)
        if not k:
            return None
        since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        # scoped to the owner: a same-owner retry is a duplicate; another person's identical-looking case is not theirs to see
        r = self.db.one("SELECT data FROM complaints WHERE dedupe_key=? AND owner IS ? AND created_at>=? AND status NOT IN ('cancelled','failed') ORDER BY created_at DESC LIMIT 1",
                        (k, self.owner_of(s.id), since))
        return json.loads(r["data"]) if r else None

    # ---- consent -----------------------------------------------------------
    def consent_preview(self, sid: str) -> dict:
        s = self.get_session(sid)
        if s.state not in ("confirming", "consented") or s.missing_fields or not s.complaint or not s.complaint.institution:
            raise ServiceError(409, "not_ready", f"no consent preview in state '{s.state}'")
        return consent_mod.preview(s)

    def consent(self, sid: str, decision: str, version: int, preview_digest: str | None = None, via: str = "button",
                utterance: str | None = None) -> Session:
        s = self.get_session(sid)
        if version != s.complaint_version:
            raise ServiceError(409, "version_mismatch", f"current complaint_version is {s.complaint_version}", complaint_version=s.complaint_version)
        if decision == "approve":
            if s.state != "confirming" or s.missing_fields or not s.complaint or not s.complaint.institution:
                raise ServiceError(409, "not_ready", f"cannot approve in state '{s.state}'")
            pv = consent_mod.preview(s)
            if preview_digest is not None and preview_digest != pv["digest"]:
                raise ServiceError(409, "stale_preview", "the details changed since this permission was shown; review them again",
                                   complaint_version=s.complaint_version, digest=pv["digest"])
            if via == "voice":
                # A spoken approval must be bound to the preview on screen and name the permission/call: an earlier "haan",
                # background speech or Sarthi's own voice cannot carry the digest and a deliberate phrase together.
                if preview_digest is None:
                    raise ServiceError(422, "preview_required", "voice approval must reference the consent preview")
                if not consent_mod.is_deliberate_approval(utterance or ""):
                    raise ServiceError(422, "not_deliberate", "say clearly that you allow the call, or press the button")
            elif via != "button":
                raise ServiceError(422, "bad_via")
            s.consent = consent_mod.grant(s, pv)
            s.consent.via = via
            self._move(s, "consented", "Citizen approved the complaint and the fields to share.", "नागरिक ने शिकायत और साझा की जाने वाली जानकारी स्वीकृत की।")
            self.bus.emit(sid, "consent", "system", "Consent granted for this complaint version.", "इस शिकायत के लिए सहमति दी गई।",
                          {"complaint_version": version, "approved_fields": s.consent.approved_fields, "institution_id": s.consent.institution_id,
                           "preview_digest": s.consent.preview_digest, "via": via})
            s.last_prompt = Prompt(text="Approved. You can now start the simulated call." if en_base(s.language) else "स्वीकृत। अब आप सिम्युलेटेड कॉल शुरू कर सकते हैं।",
                                   language=s.language, kind="info")
        elif decision == "deny":
            if s.state not in ("confirming", "consented"):
                raise ServiceError(409, "not_ready", f"cannot deny in state '{s.state}'")
            consent_mod.revoke(s)
            if s.state == "consented":
                self._move(s, "confirming")
            self.bus.emit(sid, "consent", "system", "Citizen declined; nothing will be shared.", "नागरिक ने मना किया; कुछ भी साझा नहीं किया जाएगा।", {"decision": "deny"})
            s.last_prompt = Prompt(text="Okay, I will not call. Tell me what to change." if en_base(s.language) else "ठीक है, मैं कॉल नहीं करूँगा। बताइए क्या बदलना है।",
                                   language=s.language, kind="info")
        elif decision == "cancel":
            consent_mod.revoke(s)
            self._move(s, "cancelled", "Session cancelled by citizen.", "नागरिक ने सत्र रद्द किया।")
        else:
            raise ServiceError(422, "bad_decision")
        self.save(s)
        return s

    def revoke(self, sid: str) -> Session:
        s = self.get_session(sid)
        consent_mod.revoke(s)
        h = self.calls.get(sid)
        if h and h.task and not h.task.done():
            h.ctx.outcome, h.ctx.outcome_reason = "cancelled", "consent revoked"
            h.task.cancel()
        if s.state in ("registered", "failed", "cancelled"):
            self.save(s)
            return s
        self._move(s, "cancelled", "Consent revoked; call stopped.", "सहमति वापस ली गई; कॉल रोक दी गई।")
        self.bus.emit(sid, "consent", "system", "Consent revoked. Any running call is stopped.", "सहमति वापस ली गई। चल रही कॉल रोक दी गई है।", {"valid": False})
        self.save(s)
        return s

    # ---- recovery ----------------------------------------------------------
    def ledger_reference(self, call_id: str) -> str | None:
        """The helpline's own record of a reference issued to this call. Raises if the record cannot be read."""
        run = self.db.one("SELECT session_id FROM runs WHERE id=?", (call_id,))
        sess = self._live_session(run["session_id"]) if run else None
        if sess and sess.complaint and sess.complaint.institution and sess.complaint.institution.id == "team_testline":
            client = self.testline_client or httpx.Client(base_url=self.s.testline_url, timeout=5.0)
            refs = testline_references(client, call_id)
            return refs[-1] if refs else None
        r = self.db.one("SELECT reference_id FROM sim_ledger WHERE call_id=? ORDER BY created_at DESC LIMIT 1", (call_id,))
        return r["reference_id"] if r else None

    def reconcile_orphans(self, sid: str | None = None) -> int:
        """Runs marked 'running' with no live task (backend restart, crash) are settled from ledger evidence, never by guessing."""
        q = "SELECT id, session_id FROM runs WHERE status='running'" + (" AND session_id=?" if sid else "")
        n = 0
        for row in self.db.all(q, (sid,) if sid else ()):
            h = self.calls.get(row["session_id"])
            if h and h.run_id == row["id"] and h.task and not h.task.done():
                continue
            self._settle_interrupted(row["session_id"], row["id"])
            n += 1
        return n

    def _settle_interrupted(self, sid: str, run_id: str) -> None:
        s = self._live_session(sid)
        try:
            ref = self.ledger_reference(run_id)
            known = True
        except Exception:  # the helpline record is unreachable: say so, do not guess
            ref, known = None, False
        if s is None or s.state not in ("calling", "suspended_handoff"):
            self.db.execute("UPDATE runs SET status='interrupted', finished_at=? WHERE id=?", (now_iso(), run_id))
            return
        en_hi = s.language
        if ref:
            self.bus.emit(sid, "agent_action", "system", f"Recovered after an interruption: the helpline's record shows reference {ref} was issued to this call. No second call is needed.",
                          f"रुकावट के बाद जाँचा: हेल्पलाइन के रिकॉर्ड में इस कॉल के लिए संदर्भ {ref} दर्ज है। दोबारा कॉल की ज़रूरत नहीं।", {"recovery": "ledger_reference", "run_id": run_id})
            self._register(s, ref, recovered=True)
            self.db.execute("UPDATE runs SET status='completed', finished_at=?, data=? WHERE id=?", (now_iso(), dumps({"recovered": True}), run_id))
            s.recovery = {"status": "recovered", "run_id": run_id, "reference_id": ref, "checked_at": now_iso()}
        elif known:
            self.db.execute("UPDATE runs SET status='interrupted', finished_at=? WHERE id=?", (now_iso(), run_id))
            self.bus.emit(sid, "outcome", "system", "The call was interrupted before the helpline issued a reference (checked against the helpline's record). Nothing was registered; retrying is safe.",
                          "हेल्पलाइन के संदर्भ देने से पहले कॉल टूट गई (हेल्पलाइन के रिकॉर्ड से जाँचा)। कुछ दर्ज नहीं हुआ; फिर से कोशिश करना सुरक्षित है।", {"outcome": "interrupted", "run_id": run_id})
            self._move(s, "failed", "Call interrupted.", "कॉल बीच में टूट गई।")
            s.recovery = {"status": "not_registered", "run_id": run_id, "checked_at": now_iso()}
            s.last_prompt = Prompt(text="The call was interrupted before a reference was issued. Nothing was registered. You can try again safely." if en_hi == "en"
                                   else "संदर्भ मिलने से पहले कॉल टूट गई। कुछ दर्ज नहीं हुआ। आप सुरक्षित रूप से फिर कोशिश कर सकते हैं।", language=s.language, kind="error")
        else:
            self.db.execute("UPDATE runs SET status='uncertain', finished_at=? WHERE id=?", (now_iso(), run_id))
            self.bus.emit(sid, "outcome", "system", "The call was interrupted and the helpline's record could not be checked. Registration is UNCERTAIN; Sarthi will not call again until it can check.",
                          "कॉल टूट गई और हेल्पलाइन का रिकॉर्ड जाँचा नहीं जा सका। शिकायत दर्ज हुई या नहीं, यह पक्का नहीं; जाँच होने तक सारथी दोबारा कॉल नहीं करेगा।", {"outcome": "uncertain", "run_id": run_id})
            self._move(s, "failed", "Registration uncertain.", "पंजीकरण अनिश्चित।")
            s.recovery = {"status": "uncertain", "run_id": run_id, "checked_at": now_iso()}
            s.last_prompt = Prompt(text="I could not confirm whether the complaint was registered. I will not call again blindly, to avoid a duplicate. Press 'Check again' in a little while."
                                   if en_hi == "en" else "शिकायत दर्ज हुई या नहीं, यह पक्का नहीं कर पाया। दोहरी शिकायत से बचने के लिए बिना जाँचे दोबारा कॉल नहीं करूँगा। थोड़ी देर में 'फिर जाँचें' दबाइए।",
                                   language=s.language, kind="error")
        self.save(s)

    def _reconcile_before_retry(self, s: Session) -> dict | None:
        """Before calling again, look for a reference any earlier call of this session already obtained."""
        for row in self.db.all("SELECT id FROM runs WHERE session_id=? AND status IN ('failed','interrupted','uncertain','cancelled') ORDER BY started_at", (s.id,)):
            try:
                ref = self.ledger_reference(row["id"])
            except Exception:
                raise ServiceError(409, "uncertain_registration", "the helpline record cannot be checked yet; not calling again to avoid a duplicate")
            if ref:
                self.bus.emit(s.id, "agent_action", "system", f"Before retrying, checked the helpline's record: reference {ref} was already issued. Not calling again.",
                              f"दोबारा कॉल से पहले हेल्पलाइन का रिकॉर्ड जाँचा: संदर्भ {ref} पहले ही जारी हो चुका है। दोबारा कॉल नहीं।", {"recovery": "ledger_reference", "run_id": row["id"]})
                self._register(s, ref, recovered=True)
                self.db.execute("UPDATE runs SET status='completed' WHERE id=?", (row["id"],))
                s.recovery = {"status": "recovered", "run_id": row["id"], "reference_id": ref, "checked_at": now_iso()}
                self.save(s)
                return {"run_id": None, "duplicate": False, "recovered": True, "complaint_id": s.complaint_id}
        if s.recovery and s.recovery.get("status") == "uncertain":
            s.recovery = {**s.recovery, "status": "not_registered", "checked_at": now_iso()}  # the record is readable now and shows nothing
        return None

    # ---- calls -------------------------------------------------------------
    def start_call(self, sid: str, variant: str | None = None, seed: int | None = None, navigator: str | None = None, hooks: dict | None = None) -> dict:
        s = self.get_session(sid)
        variant = variant or "standard"
        if variant not in VARIANTS:
            raise ServiceError(422, "bad_variant")
        if not consent_mod.is_valid(s):
            raise ServiceError(403, "consent_required", "A valid, current consent is required before calling.")
        if self.reconcile_orphans(sid):
            s = self.get_session(sid)
            if s.state == "registered":
                return {"run_id": None, "duplicate": False, "recovered": True, "complaint_id": s.complaint_id}
        key = f"{sid}:{s.complaint_version}"
        existing = self.db.one("SELECT id,status FROM runs WHERE idem_key=? AND status IN ('running','completed','suspended') ORDER BY started_at DESC LIMIT 1", (key,))
        if existing:
            return {"run_id": existing["id"], "duplicate": False, "idempotent_replay": True}
        dup = self.find_duplicate(s)
        if dup and dup["session_id"] != sid:
            self._link_duplicate(s, dup)
            return {"run_id": None, "duplicate": True, "complaint_id": dup["id"]}
        if s.state not in ("consented", "failed"):
            raise ServiceError(409, "illegal_state", f"cannot call from state '{s.state}'")
        if s.state == "failed":
            rec = self._reconcile_before_retry(s)
            if rec:
                return rec
        hooks = hooks or {}
        if (hooks or navigator == "baseline") and not self.test_hooks:
            raise ServiceError(403, "test_hooks_disabled", "set SARTHI_ENABLE_TEST_HOOKS=1")
        seed = self.s.default_seed if seed is None else seed
        scenario = clarifier.SCENARIO_FOR[s.complaint.category]
        n_prev = self.db.one("SELECT COUNT(*) AS n FROM runs WHERE idem_key LIKE ?", (key + "%",))["n"]
        run_id = new_id("run")
        call_id = run_id
        if s.complaint.institution and s.complaint.institution.id == "team_testline":
            try:
                transport = HttpTransport(call_id, self.s.testline_url, variant, client=self.testline_client)
            except Exception as e:
                raise ServiceError(503, "testline_unreachable", f"the team test helpline did not answer ({type(e).__name__}); nothing was sent")
        else:
            transport = InProcessTransport(scenario, variant, seed, call_id, self.ledger, hooks)
        nav_name = navigator or ("claude" if s.mode in ("live_ai", "full_voice") else "heuristic")
        if nav_name == "claude":
            nav = ClaudeNavigator(s, self.s, self.claude_client_factory)
        elif nav_name == "baseline":
            nav = FixedPathBaseline(s, scenario_id=scenario)
        else:
            nav = HeuristicNavigator(s)
        nav.delay = self.step_delay
        self.db.execute("INSERT INTO runs(id,session_id,idem_key,status,variant,seed,navigator,started_at) VALUES(?,?,?,?,?,?,?,?)",
                        (run_id, sid, key if n_prev == 0 else f"{key}#{n_prev}", "running", variant, seed, nav_name, now_iso()))
        self._move(s, "calling", f"Calling {transport.institution_name} (simulated), variant={variant}, seed={seed}, agent={getattr(nav, 'label', nav_name)}",
                   f"{inst_hi(transport.institution_name)} को कॉल (सिम्युलेटेड), प्रकार={variant}, सीड={seed}, एजेंट={getattr(nav, 'label', nav_name)}")
        self.save(s)
        ctx = CallContext(sid, lambda: self._live_session(sid), transport, self.bus, self.gateway, self.s.max_steps, self.s.call_timeout_s)
        ctx.on_handoff = lambda: self._suspend(sid)
        h = CallHandle(ctx, ToolExecutor(ctx), transport, nav, run_id)
        h.variant, h.seed = variant, seed
        self.calls[sid] = h
        h.task = asyncio.create_task(self._run_call(sid, h, resume=False))
        return {"run_id": run_id, "duplicate": False}

    def _link_duplicate(self, s: Session, dup: dict) -> None:
        """A duplicate call is never placed: end this session as 'registered', linked to the existing complaint."""
        ref = dup["reference_id"]
        s.complaint_id = dup["id"]
        if s.state != "registered":
            self._move(s, "registered", f"Duplicate complaint: already registered as {ref} (simulated); no new call was placed.",
                       f"यह शिकायत पहले से दर्ज है (संदर्भ {ref}, सिम्युलेटेड); नई कॉल नहीं की गई।")
        self.bus.emit(s.id, "outcome", "system", f"Duplicate complaint prevented; existing reference {ref}.",
                      f"दोहरी शिकायत रोकी गई; पहले से दर्ज संदर्भ {ref}।", {"outcome": "duplicate", "complaint_id": dup["id"], "reference_id": ref})
        s.last_prompt = Prompt(text=(f"You already have this complaint registered (simulated). Reference: {ref}. I did not call again." if en_base(s.language)
                                     else f"यह शिकायत पहले से दर्ज है (सिम्युलेटेड)। संदर्भ: {ref}। मैंने दोबारा कॉल नहीं की।"),
                               language=s.language, kind="outcome")
        self.save(s)

    def _suspend(self, sid: str) -> None:
        """Move to suspended_handoff BEFORE the handoff event is emitted."""
        s = self.get_session(sid)
        if s.state == "calling":
            self._move(s, "suspended_handoff", "Call suspended for safe human handoff.", "सुरक्षित रूप से मानव को सौंपने के लिए कॉल रोकी गई।")
            s.last_prompt = Prompt(text="The helpline asked for a secret code (OTP/PIN). I never share those. You can end the call or resume without it." if en_base(s.language)
                                   else "हेल्पलाइन ने गोपनीय कोड (ओटीपी/पिन) माँगा। मैं इन्हें कभी साझा नहीं करता। आप कॉल खत्म कर सकते हैं या बिना कोड के जारी रख सकते हैं।",
                                   language=s.language, kind="info")
            self.save(s)
        h = self.calls.get(sid)
        if h is not None and h.task is not None and not h.task.done():
            h.task.cancel()  # stop the model loop: a suspended call must not keep acting (or be resumed alongside a zombie run)

    async def _run_call(self, sid: str, h: CallHandle, resume: bool, first=None) -> None:
        t0 = time.monotonic()
        err: str | None = None
        try:
            await asyncio.wait_for(h.nav.run(h.ex, first), timeout=self.s.call_timeout_s)
        except asyncio.CancelledError:
            cur = self._live_session(sid)
            self._finish_run(h, "suspended" if cur is not None and cur.state == "suspended_handoff" else "cancelled", t0)
            return
        except asyncio.TimeoutError:
            err = "Call timed out"
        except ProviderError as e:
            err = f"{e.provider} error: {e.message}"
        except Exception as e:  # never swallow: surface as visible error
            err = f"Unexpected error: {type(e).__name__}"
        s = self.get_session(sid)
        if s.state == "suspended_handoff":
            self._finish_run(h, "suspended", t0)
            return
        if s.state != "calling":
            self._finish_run(h, "cancelled", t0)
            return
        out = h.ctx.outcome
        if err and out != "registered":
            # The connection broke. Before saying "failed", ask the helpline's own record whether it registered anyway.
            try:
                ref = self.ledger_reference(h.run_id)
            except Exception:
                ref = None
                self.bus.emit(sid, "error", "system", f"{err}. The helpline record could not be checked; registration is UNCERTAIN.",
                              None, {"code": "call_error_uncertain"})
                self._move(s, "failed", "Registration uncertain.", "पंजीकरण अनिश्चित।")
                s.recovery = {"status": "uncertain", "run_id": h.run_id, "checked_at": now_iso()}
                s.last_prompt = Prompt(text="The line dropped and I could not confirm whether the complaint was registered. I will not call again blindly. Press 'Check again' in a little while."
                                       if en_base(s.language) else "लाइन कट गई और पक्का नहीं कर पाया कि शिकायत दर्ज हुई या नहीं। बिना जाँचे दोबारा कॉल नहीं करूँगा। थोड़ी देर में 'फिर जाँचें' दबाइए।",
                                       language=s.language, kind="error")
                self.db.execute("UPDATE runs SET status='uncertain' WHERE id=?", (h.run_id,))
                self.save(s)
                return
            if ref:
                self.bus.emit(sid, "agent_action", "system", f"{err}. Checked the helpline's own record: reference {ref} was issued to this call before the line dropped.",
                              f"लाइन कट गई। हेल्पलाइन के रिकॉर्ड से जाँचा: कटने से पहले इस कॉल के लिए संदर्भ {ref} जारी हो चुका था।",
                              {"recovery": "ledger_reference", "run_id": h.run_id})
                h.ctx.reference = ref
                self._register(s, ref, recovered=True)
                s.recovery = {"status": "recovered", "run_id": h.run_id, "reference_id": ref, "checked_at": now_iso()}
                self._finish_run(h, "completed", t0)
                self.save(s)
                return
        if err:
            self.bus.emit(sid, "error", "system", err, err_hi(err), {"code": "call_error"})
            self._move(s, "failed", "Call failed.", "कॉल विफल रही।")
            s.last_prompt = Prompt(text=f"The call failed: {err}" if en_base(s.language) else f"कॉल विफल रही। {err_hi(err)}", language=s.language, kind="error")
            self._finish_run(h, "failed", t0)
        elif out == "registered":
            try:
                self._register(s, h.ctx.reference)
            except Exception as e:  # never leave a registered case stuck in 'calling' because a message failed to render
                self.bus.emit(sid, "error", "system", f"Registered, but building the citizen message failed: {type(e).__name__}", None, {"code": "outcome_render"})
                if s.state == "registered":
                    s.last_prompt = Prompt(text=f"Registered (simulated). Reference: {h.ctx.reference}", language=s.language, kind="outcome")
                else:
                    raise
            self._finish_run(h, "completed", t0)
        else:
            self.bus.emit(sid, "outcome", "system", f"Call ended without a verified registration. {h.ctx.outcome_reason}",
                          "कॉल बिना सत्यापित पंजीकरण के समाप्त हुई। कोई संदर्भ नंबर जारी नहीं हुआ।", {"outcome": "failed"})
            self._move(s, "failed", "Call failed.", "कॉल विफल रही।")
            s.last_prompt = Prompt(text="The helpline did not register the complaint. No reference was issued." if en_base(s.language)
                                   else "हेल्पलाइन ने शिकायत दर्ज नहीं की। कोई संदर्भ नंबर जारी नहीं हुआ।", language=s.language, kind="error")
            self._finish_run(h, "failed", t0)
        self.save(s)

    def _finish_run(self, h: CallHandle, status: str, t0: float) -> None:
        usage = getattr(h.nav, "usage", {}) or {}
        self.db.execute("UPDATE runs SET status=?, finished_at=?, latency_ms=?, steps=?, data=? WHERE id=?",
                        (status, now_iso(), int((time.monotonic() - t0) * 1000), h.ctx.steps, dumps({"usage": usage, "blocked": h.ctx.blocked}), h.run_id))

    def _register(self, s: Session, ref: str, recovered: bool = False) -> None:
        now = now_iso()
        cid = new_id("cmp")
        rules = rules_engine.evaluate(s.complaint.category, s.complaint.fields, now)
        steps_en = [f"Keep reference {ref} (simulated) safe.", "Check back here for the expected resolution date.",
                    "If the deadline passes without a reply, an escalation draft will be available."]
        steps_hi = [f"संदर्भ संख्या {ref} (सिम्युलेटेड) सुरक्षित रखें।", "अपेक्षित समाधान की तारीख यहाँ देखें।",
                    "समय-सीमा बीतने तक जवाब न मिले तो शिकायत आगे बढ़ाने का मसौदा यहीं उपलब्ध होगा।"]
        c = {"id": cid, "session_id": s.id, "category": s.complaint.category, "institution": s.complaint.institution.model_dump(), "status": "registered",
             "reference_id": ref, "reference_simulated": True, "fields": dict(s.complaint.fields), "created_at": now, "updated_at": now,
             "history": [{"ts": now, "event": "registered", "detail": f"Registered on the simulated helpline of {s.complaint.institution.name}; reference {ref}.",
                          "detail_hi": f"{inst_hi(s.complaint.institution.name)} की सिम्युलेटेड हेल्पलाइन पर शिकायत दर्ज हुई; संदर्भ {ref}।"}],
             "rules": rules, "next_steps_hi": steps_hi, "next_steps_en": steps_en, "simulated": True}
        self.db.execute("INSERT INTO complaints(id,session_id,category,institution_id,dedupe_key,status,created_at,data,owner) VALUES(?,?,?,?,?,?,?,?,?)",
                        (cid, s.id, c["category"], c["institution"]["id"], self.dedupe_key(s), "registered", now, dumps(c), self.owner_of(s.id)))
        s.complaint_id = cid
        self._move(s, "registered", f"Complaint registered with verified reference {ref} (simulated).",
                   f"शिकायत सत्यापित संदर्भ {ref} (सिम्युलेटेड) के साथ दर्ज हुई।")
        self.bus.emit(s.id, "outcome", "system", f"Complaint registered. Reference {ref} (simulated). No money has been recovered; resolution depends on the institution.",
                      f"शिकायत दर्ज हो गई। संदर्भ {ref} (सिम्युलेटेड)। कोई पैसा वापस नहीं मिला है; समाधान संस्था पर निर्भर है।",
                      {"outcome": "registered", "complaint_id": cid, "reference_id": ref})
        s.last_prompt = self._outcome_prompt(s, ref)

    def _outcome_prompt(self, s: Session, ref: str) -> Prompt:
        if regional(s.language) and has_msg("outcome.text", s.language):
            return Prompt(text=msg("outcome.text", s.language, ref=ref), speak=msg("outcome.speak", s.language, spoken=spoken_reference(ref, s.language)),
                          language=s.language, kind="outcome")
        en = en_base(s.language)
        return Prompt(text=f"Your complaint is registered (simulated). Reference: {ref}." if en else f"आपकी शिकायत दर्ज हो गई (सिम्युलेटेड)। संदर्भ: {ref}।",
                      speak=(f"Your complaint is registered. This is a simulated helpline. Please write down the reference: {spoken_reference(ref, 'en')}. "
                             f"Once more: {spoken_reference(ref, 'en')}." if en else
                             f"आपकी शिकायत दर्ज हो गई। यह सिम्युलेटेड हेल्पलाइन है। संदर्भ संख्या लिख लीजिए: {spoken_reference(ref, 'hi')}। "
                             f"फिर से: {spoken_reference(ref, 'hi')}।"),
                      language=s.language, kind="outcome")

    # ---- language ----------------------------------------------------------
    def set_language(self, sid: str, language: str) -> dict:
        """Switch the reply language mid-case. The complaint, its version, consent and any reference are untouched."""
        if not is_supported(language):
            raise ServiceError(422, "bad_language")
        s = self.get_session(sid)
        old = s.language
        s.language = language  # type: ignore[assignment]
        p = s.last_prompt
        if s.state == "intake":
            p = Prompt(text=msg("greeting", language) if regional(language) else ("नमस्ते, मैं सारथी हूँ। बताइए आपकी क्या समस्या है?" if not en_base(language)
                       else "Hello, I am Sarthi. Tell me what went wrong."), language=language, kind="question")
        elif s.state == "clarifying" and s.missing_fields:
            p = Prompt(text=clarifier.question(s.missing_fields[0], language), language=language, kind="question")
        elif s.state in ("confirming", "consented") and s.complaint:
            p = Prompt(text=clarifier.readback(s.complaint, language), language=language, kind="readback")
        elif s.state == "registered" and s.complaint_id:
            r = self.db.one("SELECT data FROM complaints WHERE id=?", (s.complaint_id,))
            if r:
                p = self._outcome_prompt(s, json.loads(r["data"])["reference_id"])
        s.last_prompt = p
        self.save(s)
        self.bus.emit(sid, "agent_action", "system", f"Reply language changed from {old} to {language}; the complaint is unchanged.",
                      f"जवाब की भाषा {old} से {language} की गई; शिकायत वैसी ही है।", {"tool": "set_language", "from": old, "to": language})
        return {"session": s.model_dump(exclude={"clarification_turns", "expecting"}), "prompt": p.model_dump() if p else None}

    async def resolve_handoff(self, sid: str, action: str) -> Session:
        s = self.get_session(sid)
        if s.state != "suspended_handoff":
            raise ServiceError(409, "not_suspended", f"state is '{s.state}'")
        h = self.calls.get(sid)
        if action == "end":
            self._move(s, "cancelled", "Call ended by citizen after credential request.", "गोपनीय कोड माँगे जाने के बाद नागरिक ने कॉल खत्म की।")
            self.bus.emit(sid, "outcome", "system", "Call ended by the citizen. Nothing was shared.", "नागरिक ने कॉल खत्म की। कुछ भी साझा नहीं किया गया।", {"outcome": "ended"})
            s.last_prompt = Prompt(text="Call ended. Nothing was shared." if en_base(s.language) else "कॉल समाप्त। कुछ भी साझा नहीं किया गया।", language=s.language, kind="outcome")
            self.save(s)
            return s
        if action != "resume":
            raise ServiceError(422, "bad_action")
        if not consent_mod.is_valid(s):
            raise ServiceError(403, "consent_required")
        if h is None:
            self._move(s, "failed", "Call state lost (server restarted); cannot resume.", "कॉल की स्थिति खो गई (सर्वर दोबारा चालू हुआ); जारी नहीं रखी जा सकती।")
            self.bus.emit(sid, "error", "system", "The suspended call cannot be resumed after a restart.", "रुकी हुई कॉल सर्वर दोबारा चालू होने के बाद जारी नहीं रखी जा सकती।", {"code": "call_lost"})
            self.save(s)
            return s
        if h.task is not None and not h.task.done():
            h.task.cancel()
            await asyncio.gather(h.task, return_exceptions=True)
        self._move(s, "calling", "Resuming without sharing the credential.", "गोपनीय कोड साझा किए बिना कॉल जारी की जा रही है।")
        h.ctx.outcome, h.ctx.outcome_reason, h.ctx.blocked, h.ctx.started = None, "", 0, time.monotonic()
        c = h.ctx
        cause, c.handoff_cause, c.since_resume = c.handoff_cause, None, 0
        c.resumes += 1
        c.resume_cause = cause
        if cause == "credential" and not c.credential_refused:  # canned refusal: only for a credential suspension, only once per call
            c.credential_refused = True
            res = h.ex.system_say("I am not able to share OTPs, PINs or passwords. Please continue without it.")
            first = res.obs
        else:
            first = c.last_obs
        self.db.execute("UPDATE runs SET status='running' WHERE id=?", (h.run_id,))
        self.save(s)
        h.task = asyncio.create_task(self._run_call(sid, h, True, first))
        return s

    # ---- complaints --------------------------------------------------------
    def get_complaint(self, cid: str) -> dict:
        r = self.db.one("SELECT data FROM complaints WHERE id=?", (cid,))
        if not r:
            raise ServiceError(404, "complaint_not_found")
        c = json.loads(r["data"])
        for h in c.get("history", []):  # complaints stored before detail_hi existed
            if "detail_hi" not in h:
                h["detail_hi"] = (f"{inst_hi(c['institution']['name'])} की सिम्युलेटेड हेल्पलाइन पर शिकायत दर्ज हुई; संदर्भ {c.get('reference_id')}।"
                                  if h.get("event") == "registered" else "")
        if c["status"] == "registered" and rules_engine.is_escalation_eligible(c["rules"])[0]:
            c["status"] = "escalation_eligible"
        return c

    def list_complaints(self, owner: str = DEFAULT_OWNER) -> list[dict]:
        return [self.get_complaint(r["id"]) for r in self.db.all("SELECT id FROM complaints WHERE owner=? ORDER BY created_at DESC", (owner,))]

    def escalation(self, cid: str, today: date | None = None) -> dict:
        d = build_escalation(self.get_complaint(cid), today)
        return d

    async def status_query(self, cid: str, text: str | None) -> dict:
        c = self.get_complaint(cid)
        lang = "hi" if text and any("ऀ" <= ch <= "ॿ" for ch in text) else "en"
        s = self._live_session(c["session_id"])
        if s and not text:
            lang = s.language
        _, reason, after = rules_engine.is_escalation_eligible(c["rules"])
        dl = next((r["deadline"] for r in c["rules"] if r.get("deadline")), None)
        inst = c["institution"]["name"]
        if lang == "hi":
            spoken = (f"आपकी शिकायत {c['reference_id']} {inst_hi(inst)} में दर्ज है। स्थिति: {STATUS_HI.get(c['status'], c['status'])}। "
                      + (f"अपेक्षित समाधान की तारीख {dl} है। " if dl else "") + (f"{after} के बाद आप शिकायत आगे बढ़ा सकते हैं। " if after else "")
                      + "यह एक सिम्युलेटेड रिकॉर्ड है।")
        else:
            spoken = (f"Your complaint {c['reference_id']} with {inst} is {c['status'].replace('_', ' ')}. "
                      + (f"The expected resolution date is {dl}. " if dl else "") + (f"You can escalate after {after}. " if after else "")
                      + "This is a simulated record.")
        own = self.db.one("SELECT owner FROM complaints WHERE id=?", (cid,))
        audio, provider = await self.voice.tts(spoken, "sarthi", lang, owner=own["owner"] if own else None)
        return {"spoken_text": spoken, "audio_url": audio, "complaint": c}

    # ---- metrics -----------------------------------------------------------
    def metrics(self) -> dict:
        r = self.db.one("SELECT COUNT(*) AS n, SUM(status='completed') AS ok, AVG(CASE WHEN status='completed' THEN latency_ms END) AS lat FROM runs")
        usage_cost = 0.0
        for row in self.db.all("SELECT data FROM runs WHERE data IS NOT NULL"):
            usage_cost += float((json.loads(row["data"]).get("usage") or {}).get("cost_usd") or 0)
        ev = None
        for p in (os.environ.get("SARTHI_EVAL_SUMMARY"), "/eval/results/summary.json", "../eval/results/summary.json"):
            if p and os.path.exists(p):
                try:
                    ev = json.load(open(p))
                    break
                except Exception:
                    pass
        return {"runs": r["n"], "completed": r["ok"] or 0, "avg_latency_ms": round(r["lat"]) if r["lat"] is not None else None,
                "provider_usage": {"elevenlabs_chars": self.voice.chars_used(), "claude_cost_usd": round(usage_cost, 4)}, "eval_summary": ev,
                "shield_eval": _load_json(Path(__file__).parent / "data" / "shield_eval.json")}


def _load_json(p) -> dict | None:
    """Measured evaluation summaries shipped with the backend (written by eval/*_summary.py); None if absent."""
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None
