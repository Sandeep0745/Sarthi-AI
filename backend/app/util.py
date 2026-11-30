from __future__ import annotations

import uuid
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


_DIGIT_HI = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ"]
_DIGIT_EN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def spoken_reference(ref: str, language: str) -> str:
    """A reference read so it can be written down: the final number digit by digit, leading zeros kept.
    'SIMBANK-UPI-2026-004512' -> 'SIMBANK, UPI, 2026, zero, zero, four, five, one, two'."""
    parts = [p for p in ref.split("-") if p]
    from app.i18n.messages import t
    local = t("digits", language) if language not in ("hi", "en") else None
    names = local.split() if local else _DIGIT_HI if language in ("hi", "pa", "mr", "gu") else _DIGIT_EN
    out = []
    for i, p in enumerate(parts):
        if p.isdigit() and (i == len(parts) - 1 or len(p) != 4):
            out.append(", ".join(names[int(d)] for d in p))
        else:
            out.append(" ".join(p) if p.isalpha() and len(p) <= 3 else p)
    return ", ".join(out)
