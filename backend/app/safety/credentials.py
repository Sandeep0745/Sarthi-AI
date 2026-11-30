"""Credential detector for outbound agent text and inbound helpline requests."""
from __future__ import annotations

import re

_KW = (r"(otp|o\.?\s?t\.?\s?p|one[\s-]?time[\s-]?(?:password|pin|code)|pin|upi[\s-]?pin|mpin|cvv|cvc|password|pasword|passwd|passcode|"
       r"card\s*number|aadhaar\s*number|aadhar\s*number|ओटीपी|ओ\.?\s?टी\.?\s?पी|पिन|एमपिन|पासवर्ड|पासकोड|सीवीवी|सी\.?\s?वी\.?\s?वी|सीवीसी|आधार\s*नंबर|कार्ड\s*नंबर)")
_REQ = r"(share|send|tell|provide|enter|give|read\s*out|read\s*(?:me|it)|डालिए|डालें|daaliye|daalo|पढ़कर\s*सुनाइए|dictate|confirm|verify|need|require|batao|bataiye|bata\s|bataen|bhejo|bhejiye|dijiye|dena|de\s*do|बताइए|बताएं|बताओ|भेजें|भेजिए|दीजिए|दें|साझा|बोलिए|चाहिए)"
_KW_RE = re.compile(_KW, re.I)
# one-time codes described without the word OTP: "the code we sent", "number in the SMS", "the three digits on the back"
_CODE_RE = re.compile(r"((?:six|6|four|4)[\s-]?digit\s+code|code\s+(?:we\s+)?(?:just\s+)?(?:sent|received|you\s+received)|"
                      r"(?:number|code)\s+in\s+the\s+sms|code\s+aaya|ek\s+code|teen\s+number|three\s+digits|"
                      r"अंकों\s+का\s+कोड|कोड\s+आया|आया\s+.{0,20}कोड|expiry\s+date)", re.I)
# a sentence that warns against sharing ("never share your OTP") is not a request
_WARN = re.compile(r"(never|do\s*not|don'?t|should\s*not|\bmat\b|kabhi\s+(?:na|nahi|nahin)|कभी\s*(?:न|नहीं)|न\s+करें|नहीं\s+माँगता|नहीं\s+मांगता|मत\s)", re.I)
_REQ_RE = re.compile(_REQ, re.I)
_CARD = re.compile(r"\b(?:\d[ -]?){15}\d\b")
_AADHAAR = re.compile(r"\b\d{4}[ -]\d{4}[ -]\d{4}\b")
_KW_VAL = re.compile(_KW + r"[^\n]{0,20}?(?<![0-9०-९])[0-9०-९]{3,8}(?![0-9०-९])", re.I)


def requests_credential(text: str) -> bool:
    """True if inbound helpline text asks the citizen for a secret."""
    if not text:
        return False
    for sentence in re.split(r"[.!?\n।]", text):
        if _WARN.search(sentence):
            continue
        if (_KW_RE.search(sentence) or _CODE_RE.search(sentence)) and _REQ_RE.search(sentence):
            return True
    return False


def contains_credential(text: str) -> str | None:
    """Return a reason if outbound text appears to carry a credential value."""
    if not text:
        return None
    if _KW_VAL.search(text):
        return "otp_pin_value"
    if _CARD.search(text):
        return "card_number"
    if _AADHAAR.search(text):
        return "aadhaar_number"
    return None
