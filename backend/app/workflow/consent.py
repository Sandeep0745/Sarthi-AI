"""Consent: explicit, versioned, revocable.

One server-side preview (destination, exact fields, permitted actions, complaint version) is the single source
for the consent screen, the spoken readback, the approval and the gateway's disclosure check.
"""
from __future__ import annotations

import hashlib
import json
import re

from app.hi import inst_hi
from app.i18n import en_base, regional
from app.i18n.messages import t as msg
from app.models import Consent, Session
from app.receipts.receipt import FIELD_LABEL
from app.util import new_id, now_iso

PERMITTED_ACTIONS = ["navigate_helpline", "disclose_approved_fields", "record_reference"]
ACTION_LABEL = {
    "navigate_helpline": ("Navigate the helpline menu", "हेल्पलाइन का मेन्यू चलाना"),
    "disclose_approved_fields": ("Share only the details listed above", "सिर्फ़ ऊपर लिखी जानकारी बताना"),
    "record_reference": ("Note the complaint reference number", "शिकायत संख्या लिख लेना"),
}
NEVER = [("Share an OTP, PIN or password", "OTP, PIN या पासवर्ड बताना"),
         ("Send money or agree to anything else", "पैसे भेजना या किसी और बात पर हामी भरना")]
NEVER_DISCLOSE = {"description"}
# Only fields with a known meaning can be disclosed; anything else an extractor invents is withheld.
DISCLOSABLE = set(FIELD_LABEL)


_MONTH_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
_MONTH_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _display(k: str, v) -> tuple[str, str]:
    m = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", str(v))
    if m and (k.endswith("_date") or k.endswith("_month")):
        y, mo, d = int(m.group(1)), int(m.group(2)), m.group(3)
        if 1 <= mo <= 12:
            day = f"{int(d)} " if d else ""
            return f"{day}{_MONTH_EN[mo - 1]} {y}", f"{day}{_MONTH_HI[mo - 1]} {y}"
    if k.endswith("_inr"):
        n = f"₹{int(v):,}" if isinstance(v, (int, float)) or str(v).isdigit() else str(v)
        n = _indian(n)
        return n, n
    if k == "phone_last4":
        return f"ending {v}", f"अंतिम अंक {v}"
    return str(v), str(v)


def _indian(s: str) -> str:
    m = re.fullmatch(r"₹([\d,]+)", s)
    if not m:
        return s
    d = m.group(1).replace(",", "")
    if len(d) <= 3:
        return "₹" + d
    head, tail = d[:-3], d[-3:]
    head = re.sub(r"(\d)(?=(\d{2})+$)", r"\1,", head)
    return f"₹{head},{tail}"


def _short_date(v) -> str:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(v))
    return f"{int(m.group(3))}/{int(m.group(2))}/{m.group(1)}" if m else str(v)


def spoken_label(label: str) -> str:
    """'Amount (INR)' -> 'Amount' for speech; the value already says rupees."""
    return re.sub(r"\s*\((?:₹|INR)\)", "", label)


def preview(session: Session) -> dict:
    """Exactly what the citizen is asked to approve. Raises ValueError if there is nothing to consent to."""
    c = session.complaint
    if c is None or c.institution is None:
        raise ValueError("no complaint to consent to")
    present = {k: v for k, v in c.fields.items() if v not in (None, "")}
    shared = sorted(k for k in present if k in DISCLOSABLE and k not in NEVER_DISCLOSE)
    withheld = sorted(k for k in present if k not in shared)
    fields = []
    for k in shared:
        en, hi = _display(k, present[k])
        fields.append({"key": k, "label_en": FIELD_LABEL[k][0], "label_hi": FIELD_LABEL[k][1], "value": present[k], "display_en": en, "display_hi": hi})
    inst = c.institution.name
    dest_en, dest_hi = inst.replace(" (Simulated)", ""), inst_hi(inst).replace(" (सिम्युलेटेड)", "").replace(" (Simulated)", "")
    list_en = "; ".join(f"{spoken_label(f['label_en'])}: {f['display_en']}" for f in fields)
    list_hi = "; ".join(f"{spoken_label(f['label_hi'])}: {f['display_hi']}" for f in fields)
    spoken_en = (f"I will call the simulated helpline of {dest_en}. I will share only: {list_en}. "
                 "I will never share an OTP, PIN or password, and never agree to send money. Press the button to allow this.")
    spoken_hi = (f"मैं {dest_hi} की सिम्युलेटेड हेल्पलाइन पर कॉल करूँगा। सिर्फ़ ये बताऊँगा: {list_hi}। "
                 "OTP, PIN या पासवर्ड कभी नहीं बताऊँगा, और पैसे भेजने पर हामी नहीं भरूँगा। अनुमति हो तो बटन दबाइए।")
    core = {"complaint_version": session.complaint_version, "institution_id": c.institution.id,
            "fields": {k: present[k] for k in shared}, "permitted_actions": PERMITTED_ACTIONS}
    digest = hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]
    # the session's own language: what is shown as `label`/`display` and spoken as `spoken`
    lang = session.language
    base_hi = not en_base(lang)
    for f in fields:
        loc = msg(f"label.{f['key']}", lang) if regional(lang) else None
        f["label"] = loc or (f["label_hi"] if base_hi else f["label_en"])
        f["display"] = _short_date(f["value"]) if (regional(lang) and f["key"].endswith("_date")) else (f["display_hi"] if base_hi else f["display_en"])
    actions = [{"key": a, "label_en": ACTION_LABEL[a][0], "label_hi": ACTION_LABEL[a][1],
                "label": msg(f"action.{a}", lang) or (ACTION_LABEL[a][1] if base_hi else ACTION_LABEL[a][0])} for a in PERMITTED_ACTIONS]
    never = [{"label_en": en, "label_hi": hi, "label": msg(f"never.{i}", lang) or (hi if base_hi else en)} for i, (en, hi) in enumerate(NEVER)]
    spoken = spoken_hi if lang == "hi" else spoken_en if lang == "en" else (
        msg("consent", lang, inst=dest_en, list="; ".join(f"{spoken_label(f['label'])}: {f['display']}" for f in fields))
        or (spoken_hi if base_hi else spoken_en))
    return {"session_id": session.id, "complaint_version": session.complaint_version, "digest": digest, "language": lang,
            "institution": {"id": c.institution.id, "name": inst, "name_en": dest_en, "name_hi": dest_hi, "simulated": True},
            "fields": fields, "withheld": withheld,
            "permitted_actions": actions, "never": never,
            "spoken": spoken, "spoken_en": spoken_en, "spoken_hi": spoken_hi}


def grant(session: Session, pv: dict | None = None) -> Consent:
    pv = pv or preview(session)
    return Consent(id=new_id("cns"), complaint_version=pv["complaint_version"], institution_id=pv["institution"]["id"],
                   approved_fields=[f["key"] for f in pv["fields"]], permitted_actions=list(PERMITTED_ACTIONS), granted_at=now_iso(),
                   preview_digest=pv["digest"])


def is_valid(session: Session) -> bool:
    c = session.consent
    return bool(c and c.revoked_at is None and c.complaint_version == session.complaint_version
                and session.complaint and session.complaint.institution
                and session.complaint.institution.id == c.institution_id)


def revoke(session: Session) -> None:
    if session.consent and session.consent.revoked_at is None:
        session.consent.revoked_at = now_iso()
    refresh(session)


def refresh(session: Session) -> None:
    if session.consent:
        session.consent.valid = is_valid(session)


_APPROVE = ["haan", "han ", "haa", "yes", "yeah", "yep", "ok", "okay", "theek", "thik", "sahi", "kar do", "karo", "kijiye",
            "go ahead", "approve", "proceed", "confirm", "हाँ", "हां", "ठीक", "सही", "करो", "कर दो", "कीजिए"]
_DENY = ["nahi", "nahin", "nhi", "no", "mat ", "stop", "cancel", "ruk", "wait", "galat", "wrong", "नहीं", "मत", "रुको", "रुकिए", "गलत", "बंद"]


# A deliberate spoken approval names the permission or the call, not just "haan".
_DELIBERATE = ["anumati deta", "anumati deti", "anumati hai", "ijazat", "izazat", "call karo", "call kar do", "call kijiye", "call shuru",
               "i allow", "i approve", "start the call", "go ahead and call", "permission granted",
               "अनुमति देता", "अनुमति देती", "अनुमति है", "इजाज़त", "इजाजत", "कॉल करो", "कॉल कर दो", "कॉल कीजिए", "कॉल शुरू"]


def is_deliberate_approval(text: str) -> bool:
    """Spoken approval on the consent screen: an approval naming the permission/call, with no denial or question."""
    t = " " + re.sub(r"[^\w\u0900-\u097F]+", " ", text.lower()).strip() + " "
    if "?" in text or any(f" {w.strip()} " in t for w in _DENY):
        return False
    return any(p in t for p in _DELIBERATE)


_REPEAT = ["dobara", "phir se", "fir se", "repeat", "again", "say that again", "दोबारा", "फिर से", "फिर बोलो", "दुबारा"]
_STOP = ["ruko", "ruk jao", "bas", "chup", "stop", "be quiet", "रुको", "रुक जाओ", "बस", "चुप"]


def classify_voice_command(text: str) -> str | None:
    """'repeat' | 'stop' | None. Checked only when an utterance carries no complaint facts."""
    t = " " + re.sub(r"[^\w\u0900-\u097F]+", " ", text.lower()).strip() + " "
    if any(f" {w} " in t for w in _REPEAT):
        return "repeat"
    negated = any(f" {w} " in t for w in ("nahi", "nahin", "nhi", "no", "galat", "नहीं", "गलत"))  # "nahi ruko" = deny, not stop
    if len(t.split()) <= 3 and not negated and any(f" {w} " in t for w in _STOP):
        return "stop"
    return None


def classify_approval(text: str) -> str:
    """'approve' | 'deny' | 'ambiguous'. Voice approval is never final; the UI button grants consent."""
    raw = text.lower()
    t = " " + re.sub(r"[^\w\u0900-\u097F]+", " ", raw).strip() + " "
    a = any(f" {w.strip()} " in t for w in _APPROVE)
    d = any(f" {w.strip()} " in t for w in _DENY)
    if "?" in raw or any(f" {w} " in t for w in ("pehle", "पहले", "but", "lekin", "लेकिन")):
        return "ambiguous"
    if a and d or not (a or d):
        return "ambiguous"
    return "approve" if a else "deny"
