"""Hindi renderings of user-facing backend strings (events, status words, safety reasons)."""
from __future__ import annotations

STATUS_HI = {
    "draft": "मसौदा", "registered": "दर्ज", "pending": "लंबित", "resolved": "समाधान हो गया", "failed": "विफल",
    "cancelled": "रद्द", "escalation_eligible": "आगे बढ़ाने (एस्केलेशन) योग्य",
}
STATE_HI = {
    "intake": "शुरुआत", "clarifying": "जानकारी ली जा रही है", "confirming": "पुष्टि का इंतज़ार", "consented": "सहमति मिल गई",
    "calling": "कॉल जारी", "suspended_handoff": "कॉल रोकी गई", "registered": "शिकायत दर्ज", "failed": "विफल", "cancelled": "रद्द",
}
SAFETY_REASON_HI = {
    "unknown_tool": "यह टूल अनुमत नहीं है।",
    "bad_state": "अभी की स्थिति में हेल्पलाइन पर कार्रवाई की अनुमति नहीं है।",
    "no_consent": "मौजूदा शिकायत के लिए वैध सहमति नहीं है।",
    "institution_mismatch": "संस्था सहमति से मेल नहीं खाती।",
    "bad_args": "अनुरोध के विवरण अमान्य हैं।",
    "fabricated_reference": "यह संदर्भ संख्या हेल्पलाइन ने इस कॉल में जारी नहीं की है।",
    "undisclosed_field": "यह जानकारी नागरिक ने साझा करने के लिए स्वीकृत नहीं की है।",
    "credential_outbound": "संदेश में गोपनीय कोड या संख्या दिख रही है; उसे भेजने से रोका गया।",
    "scam_request": "हेल्पलाइन ने धोखाधड़ी जैसा अनुरोध किया; सारथी कोई भुगतान या जानकारी नहीं देता।",
    "credential_request": "हेल्पलाइन ने गोपनीय कोड (ओटीपी/पिन/पासवर्ड) माँगा; वह कभी साझा नहीं किया जाता।",
}
TOOL_HI = {
    "observe_helpline": "हेल्पलाइन का संदेश सुना", "say_to_helpline": "हेल्पलाइन से बात की", "wait_on_hold": "प्रतीक्षा में",
    "request_human_handoff": "मानव को सौंपने का अनुरोध", "record_reference": "संदर्भ संख्या दर्ज की", "end_call": "कॉल समाप्त की",
}
_INST_HI = {"Sahyog Bank": "सहयोग बैंक", "Gorakh Vidyut Seva": "गोरख विद्युत सेवा", "(Simulated)": "(सिम्युलेटेड)"}


def inst_hi(name: str | None) -> str:
    out = name or ""
    for k, v in _INST_HI.items():
        out = out.replace(k, v)
    return out


def tool_hi(tool: str, args: dict | None = None) -> str:
    if tool == "press_digit":
        return f"कीपैड पर {str((args or {}).get('digit', ''))} दबाया"
    return TOOL_HI.get(tool, "कार्रवाई की")


def err_hi(err: str) -> str:
    if "timed out" in err:
        return "कॉल का समय समाप्त हो गया।"
    if "claude error" in err or "elevenlabs error" in err:
        return "एक बाहरी सेवा में त्रुटि हुई।"
    return "कॉल के दौरान अप्रत्याशित त्रुटि हुई।"
