"""Redaction: phone / account / UPI ref numbers -> last 4; credentials -> [redacted]."""
from __future__ import annotations

import re

_D = "0-9०-९"  # ASCII + Devanagari digits
_KWD = (r"(?<![A-Za-z\u0900-\u097F])(?:otp|o\.?\s?t\.?\s?p|mpin|upi\s?pin|pinn?|cvv|cvc|password|pasword|passwd|passcode|"
        r"ओटीपी|ओ\.?\s?टी\.?\s?पी|एमपिन|पिन|पासवर्ड|पासकोड|सीवीवी|सी\.?\s?वी\.?\s?वी|सीवीसी)(?![A-Za-z\u0900-\u097F])")
_FILL = (r"(?:\s|[:=\-\u2013\u2014,.]|(?:is|hai|hain|was|tha|thi|number|no|code|my|mera|meri|mere|ye|yeh|ka|ki|"
         r"है|हैं|था|थी|नंबर|नम्बर|कोड|मेरा|मेरी|मेरे|यह|ये|का|की)(?![A-Za-z\u0900-\u097F]))*")
_VAL = rf"(?:[{_D}](?:[ \-]?[{_D}]){{2,9}}|[A-Za-z0-9]{{3,8}})(?![A-Za-z{_D}])"
# keyword then value ("OTP is 123456", "ओटीपी ७३९१०४ है"); value then keyword ("739104 मेरा ओटीपी है")
_CRED_FWD = re.compile(rf"(?P<kw>{_KWD})(?P<gap>{_FILL})(?P<val>{_VAL})", re.I)
_CRED_REV = re.compile(rf"(?<![{_D}])(?P<val>[{_D}](?:[ \-]?[{_D}]){{3,9}})(?P<gap>{_FILL})(?P<kw>{_KWD})", re.I)
_LONG = re.compile(r"(?<![\w-])(\+?91[-\s]?)?(\d[\d\s-]{7,}\d)(?![\w])")
_KEYS_LAST4 = {"upi_ref", "consumer_number", "account_number", "phone", "card_number"}


def _mask_digits(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group(2))
    if len(digits) < 9:
        return m.group(0)
    return "****" + digits[-4:]


def redact_credentials(text: str | None) -> str:
    """Replace OTP/PIN/CVV/password values (English, Hinglish, Devanagari, Devanagari digits) with [redacted]."""
    if not text:
        return text or ""
    t = _CRED_FWD.sub(lambda m: f"{m.group('kw')}{m.group('gap')}[redacted]" if any(c.isdigit() for c in m.group("val")) else m.group(0), text)
    return _CRED_REV.sub(lambda m: f"[redacted]{m.group('gap')}{m.group('kw')}", t)


def redact(text: str | None) -> str:
    if not text:
        return text or ""
    return _LONG.sub(_mask_digits, redact_credentials(text))


def mask_last4(value) -> str:
    s = re.sub(r"\s", "", str(value))
    return "****" + s[-4:] if len(s) > 4 else s


def redact_data(obj):
    """Deep-redact structures destined for events/logs."""
    if isinstance(obj, dict):
        return {k: (mask_last4(v) if k in _KEYS_LAST4 and v else redact_data(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_data(v) for v in obj]
    if isinstance(obj, str):
        return redact(obj)
    return obj
