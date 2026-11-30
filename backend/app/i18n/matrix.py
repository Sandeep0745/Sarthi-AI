"""Per-language capability matrix for the two workflows. Levels are claims; tests/test_locales.py checks each
'text_tested' claim against a fixture that actually runs. Nothing here is 'verified' until a human check is recorded."""
from __future__ import annotations

from app.i18n import LOCALES
from app.i18n.messages import coverage

# Written fixtures exercised by tests/test_locales.py (language -> workflows with a passing extraction fixture)
EXTRACTION_FIXTURES = {
    "en": {"upi", "electricity"}, "hi": {"upi", "electricity"},
    "pa": {"upi", "electricity"}, "mr": {"upi", "electricity"}, "bn": {"upi", "electricity"}, "gu": {"upi", "electricity"},
    "ta": {"upi", "electricity"}, "te": {"upi", "electricity"}, "kn": {"upi", "electricity"}, "ml": {"upi", "electricity"},
    "or": {"upi", "electricity"}, "as": {"upi", "electricity"},
}
# Spoken journeys completed by a person and recorded in docs/PHONE_CHECK.md. Empty until the team fills it in.
SPEAKER_VERIFIED: dict[str, set[str]] = {}


def _level_ui(code: str) -> str:
    return "text_tested" if code in ("en", "hi") else f"fallback:{LOCALES[code]['ui']}"


def capability_matrix() -> dict:
    rows = []
    for code, loc in LOCALES.items():
        cov = coverage(code) if code not in ("en", "hi") else {"core": "native", "extra": "native", "missing_core": [], "fallback": None}
        core_done = not cov["missing_core"]
        for wf in ("upi", "electricity"):
            verified = wf in SPEAKER_VERIFIED.get(code, set())
            rows.append({
                "language": code, "name": loc["name"], "native": loc["native"], "workflow": wf, "bcp47": loc["bcp47"],
                "ui": _level_ui(code),
                "prompts": "text_tested" if code in ("en", "hi") or core_done else f"partial:{cov['core']}",
                "extraction": "text_tested" if wf in EXTRACTION_FIXTURES.get(code, set()) else "untested",
                "stt": "verified" if verified else "voice_preview",   # browser recogniser locale wired; device support varies
                "tts": "verified" if verified else "voice_preview",   # device voice for the locale, if the device has one
                "warnings": "text_tested" if code in ("en", "hi") or cov["extra"].split("/")[0] == cov["extra"].split("/")[1] else ("partial:reason_in_" + str(cov["fallback"]) if core_done else "fallback"),
                "receipts": "text_tested" if code in ("en", "hi") else "fallback:en+hi",
                "spoken_journey": "verified" if verified else ("awaiting team phone check" if code in ("hi", "en") else "awaiting fluent review"),
                "strings": "original" if code in ("en", "hi") else "draft, awaiting fluent review",
            })
    return {"levels": ["none", "fallback", "untested", "partial", "text_tested", "voice_preview", "verified"], "rows": rows,
            "locales": [{"code": c, **{k: v for k, v in l.items() if k != "block"}} for c, l in LOCALES.items()]}
