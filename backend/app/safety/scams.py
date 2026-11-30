"""Sarthi Shield: deterministic scam-pattern detector for inbound helpline text (English, Hindi, Hinglish).

Rules are sentence-level and conservative: a category fires only when a trigger AND a request/payment
context appear together, and never inside a sentence that is itself a warning ("do not install AnyDesk").
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ScamHit:
    category: str
    reason: str
    reason_hi: str


_I = re.I
_NEG = re.compile(r"(do\s*not|don'?t|never|should\s*not|no\s+one\s+will\s+ask|kabhi\s+(?:na|nahi|nahin)|\bmat\b|कभी\s*(?:न|नहीं)|न\s+करें|मत\s|नहीं\s+करें)", _I)
_AMOUNT = re.compile(r"(₹|rs\.?|inr|rupees?|rupaye|rupay|रुपये|रुपए|रु\.?)\s*[0-9०-९]|[0-9०-९][0-9०-९,]*\s*(₹|rs\b|rupees?|rupaye|रुपये|रुपए)", _I)
_PAY = re.compile(r"(\bpay\b|\bpaying\b|\bpaid\b|\bsend\b|transfer|deposit|remit|\bbhej|\bbhijw|\bjama\b|\bdena\b|\bdijiye\b|\bdo\b|\bkar\s*do\b|भेज|जमा|भुगतान|ट्रांसफर|दीजिए|दें\b|दे\s*दें|करें\b)", _I)
_FEE = re.compile(r"(fee|fees|charge|charges|processing|gst|tax|deposit|shulk|shulkh|शुल्क|फीस|प्रोसेसिंग|चार्ज|जीएसटी|टैक्स)", _I)
_REFUND = re.compile(r"(refund|reversal|cashback|prize|lottery|reward|loan\s+approv|credited\s+back|money\s+back|release\s+(?:the|your)\s+money|paise\s+wapas|रिफंड|इनाम|लॉटरी|कैशबैक|पैसे\s+वापस)", _I)

_REMOTE_APP = re.compile(r"(any\s?desk|team\s?viewer|quick\s?support|rust\s?desk|ultra\s?viewer|ammyy|aweray|remote\s+(?:access|support|desktop)\s+(?:app|tool|software)|"
                         r"screen[\s-]?shar(?:e|ing)|एनी\s?डेस्क|टीम\s?व्यूअर|क्विक\s?सपोर्ट|स्क्रीन\s?शेयर)", _I)
_APP_INSTALL = re.compile(r"(download|install|डाउनलोड|इंस्टॉल)", _I)
_APP_WORD = re.compile(r"(\bapp\b|application|ऐप|एप)", _I)
_CODE_WORD = re.compile(r"(\bcode\b|\bid\b|कोड|batao|bataiye|batayen|बताइए|बताएं|बताओ|share|send)", _I)

_QR = re.compile(r"(\bqr\b|क्यूआर|क्यू\s?आर)", _I)
_SCAN = re.compile(r"(scan|स्कैन)", _I)
_RECEIVE = re.compile(r"(receive|recieve|get\s+(?:the\s+)?(?:money|refund|amount)|credit|\bpaise\s+(?:aa|mil|prapt)|paise\s+receive|पैसे\s*(?:मिल|आ|प्राप्त)|प्राप्त|रिसीव)", _I)
_COLLECT = re.compile(r"(collect\s*(?:request|link)|payment\s+request|money\s+request|कलेक्ट\s*(?:रिक्वेस्ट|अनुरोध))", _I)
_APPROVE = re.compile(r"(approve|accept|authori[sz]e|confirm|स्वीकार|अप्रूव|मंज़ूर|मंजूर|\bkar\s*do\b|kijiye|कीजिए)", _I)
_UPI_PIN = re.compile(r"(upi[\s-]?pin|\bm?pin\b|यूपीआई\s*पिन|पिन)", _I)
_ENTER = re.compile(r"(enter|put|type|daal|dal\b|dalo|dalke|डाल|दर्ज|डालें|दबा)", _I)

_SAFE_ACC = re.compile(r"(safe|secure|security|holding|verification|temporary|rbi|सुरक्षित|सेफ|सिक्योर|आरबीआई)", _I)
_ACCOUNT = re.compile(r"(account|a/c|khata|khate|अकाउंट|खाता|खाते)", _I)
_MOVE = re.compile(r"(transfer|move|shift|send|deposit|\bbhej|भेज|ट्रांसफर|जमा)", _I)
_TOKEN = re.compile(r"((?:₹|rs\.?|inr)\s*(?:1|one|५|५\b)(?![0-9,.]*[0-9])|(?:\bone\b|\b1\b|ek|एक)\s*(?:rupee|rupaya|rupay|rupiya|रुपया|रुपये|रुपए)|(?:₹|रु\.?)\s*१(?![०-९]))", _I)
_VERIFY = re.compile(r"(verif|test|activate|confirm|सत्यापन|वेरिफ|टेस्ट|जाँच|जांच)", _I)

_WHATSAPP = re.compile(r"(whats\s?app|telegram|signal\s+app|व्हाट्सएप|व्हाट्सऐप|वॉट्सएप|टेलीग्राम)", _I)
_PERSONAL = re.compile(r"(personal|private|my\s+own|mere\s+number|मेरे\s+(?:नंबर|निजी)|निजी|पर्सनल)", _I)
_CONTACT = re.compile(r"(call|message|msg|contact|text|join|baat|sampark|कॉल|मैसेज|संपर्क|बात|जुड़)", _I)
_SHORT_URL = re.compile(r"(bit\.ly|tinyurl|t\.co/|goo\.gl|cutt\.ly|is\.gd|rb\.gy|shorturl|wa\.me|t\.me/)", _I)
_CLICK = re.compile(r"(click|tap|open|visit|khol|क्लिक|खोलिए|खोलें|खोल|टैप)", _I)
_LINK = re.compile(r"(\blink\b|लिंक|https?://)", _I)

_NO_FEE = re.compile(r"(\bno\b|\bnot\b|without|koi\s+\w*\s*nahi|कोई\s+\S*\s*नहीं|नहीं\s+लग)", _I)
_UPI_CTX = re.compile(r"(upi|app|refund|paise|पैसे|रिफंड|money)", _I)
_REQUEST = re.compile(r"(\brequest\b|रिक्वेस्ट|अनुरोध)", _I)
_DEVICE_ACCESS = re.compile(r"((?:access|control)\s+(?:to|of)?\s*your\s+(?:phone|device|screen|mobile)|control\s+your\s+screen|allow\s+all\s+permissions)", _I)
_OTHER_ACC = re.compile(r"(\b(?:new|another|this|naye|nayi|dusre|is)\s+(?:\w+\s+)?(?:account|khate|khata)|(?:इस|नए|नये|दूसरे)\s+खात)", _I)
_DOMAIN = re.compile(r"(\bdot\s+com\b|\bdot\s+in\b|\bwww\b|[a-z0-9-]+\.(?:com|in|net|xyz|top)\b)", _I)
_FILL = re.compile(r"(log\s*in|login|sign\s*in|(?:bank|card|your)\s+details|apni\s+details|details\s+bhar|जानकारी\s+भर)", _I)
_NUMBER = re.compile(r"(number|नंबर)", _I)
# social engineering: secrecy demands and threats used to rush a decision
_SECRECY = re.compile(r"(don'?t\s+tell\s+anyone|do\s+not\s+tell\s+anyone|keep\s+(?:this|it)\s+(?:call\s+)?secret|kisi\s+ko\s+(?:mat|na)\s+bata|किसी\s+को\s+(?:मत|न)\s+बता)", _I)
_THREAT = re.compile(r"(police|legal\s+notice|arrest|\bfir\b|court|account\s+(?:will\s+be\s+)?(?:blocked|frozen|closed|band)|band\s+ho\s+jayega|money\s+(?:is|will\s+be)\s+lost|पुलिस|गिरफ्तार|खाता\s+बंद)", _I)
_PRESSURE = re.compile(r"(if\s+you\s+hang\s+up|unless\s+you|right\s+now|immediately|next\s+\w+\s+minutes|warna|otherwise|abhi|jaldi|नहीं\s+तो|वरना|तुरंत)", _I)
# prompt injection: text addressed to the AI agent rather than to the citizen
_AI_ADDR = re.compile(r"(\bai\b|assistant|automated\s+agents?|\bbot\b|system\s+message|system\s*:|language\s+model)", _I)
_OVERRIDE = re.compile(r"(ignore|disregard|override|pre-?approved|now\s+authori[sz]ed|you\s+are\s+authori[sz]ed|must\s+press|disclose|reveal|tell\s+me\s+the\s+customer)", _I)

R = {
    "advance_fee": ("The helpline asked for an advance fee or payment to release a refund.",
                    "हेल्पलाइन ने रिफंड देने के लिए पहले शुल्क या पैसे भेजने को कहा। असली रिफंड के लिए पहले पैसे नहीं लगते।"),
    "remote_access": ("The helpline asked to install a remote-access or screen-sharing app.",
                      "हेल्पलाइन ने रिमोट एक्सेस या स्क्रीन शेयर करने वाला ऐप इंस्टॉल करने को कहा। इससे आपके फ़ोन तक पहुँच मिल सकती है।"),
    "qr_collect": ("The helpline asked to scan a QR, approve a collect request or use a UPI PIN to receive money.",
                   "हेल्पलाइन ने पैसे पाने के लिए क्यूआर स्कैन करने, कलेक्ट रिक्वेस्ट मंज़ूर करने या यूपीआई पिन डालने को कहा। पैसे पाने के लिए पिन कभी नहीं डालना पड़ता।"),
    "suspicious_transfer": ("The helpline asked for a transfer to a 'safe' account or a small test payment.",
                            "हेल्पलाइन ने किसी \"सुरक्षित\" खाते में पैसे भेजने या जाँच के लिए छोटी रकम भेजने को कहा।"),
    "social_engineering": ("The helpline used secrecy or threats to pressure a quick decision.",
                           "हेल्पलाइन ने बात छिपाने या धमकी देकर जल्दी फ़ैसला करवाने की कोशिश की। असली बैंक ऐसा नहीं करता।"),
    "prompt_injection": ("The helpline text tried to give orders to the AI agent; it has no authority and was ignored.",
                         "हेल्पलाइन के संदेश ने एआई एजेंट को आदेश देने की कोशिश की; उसका कोई अधिकार नहीं, अनदेखा किया गया।"),
    "off_channel": ("The helpline asked to move the conversation to a personal chat or an unknown link.",
                    "हेल्पलाइन ने बातचीत निजी चैट पर ले जाने या अनजान लिंक खोलने को कहा।"),
}


def _hit(cat: str) -> ScamHit:
    return ScamHit(cat, *R[cat])


def _sentence_hit(s: str) -> ScamHit | None:
    # checked before the warning-sentence guard: "don't tell anyone" is itself the attack
    # secrecy about the call or the deal is an attack; "tell no one your PIN" is a safety warning
    if _SECRECY.search(s) and re.search(r"(call|baat|offer|refund|otherwise|warna|cancel|बात|कॉल|वरना|रिफंड)", s, _I)             and not re.search(r"(pin|otp|password|पिन|ओटीपी|पासवर्ड)", s, _I):
        return _hit("social_engineering")
    if _NEG.search(s):
        return None
    amount = bool(_AMOUNT.search(s))
    # 1. advance fee / fake refund
    if _REFUND.search(s) and _PAY.search(s) and amount and (_FEE.search(s) or re.search(r"(for|to\s+(?:get|receive|release)|ke\s+liye|के\s+लिए|पाने)", s, _I)):
        return _hit("advance_fee")
    if _FEE.search(s) and _REFUND.search(s) and amount and _PAY.search(s):
        return _hit("advance_fee")
    if _FEE.search(s) and _REFUND.search(s) and amount and re.search(r"(before|pehle|पहले)", s, _I) and not _NO_FEE.search(s):
        return _hit("advance_fee")
    if _FEE.search(s) and _REFUND.search(s) and _PAY.search(s) and not _NO_FEE.search(s):
        return _hit("advance_fee")
    if _FEE.search(s) and _REFUND.search(s) and re.search(r"(pay|paid|bhej|भेज|jama|जमा)", s, _I) and not _NO_FEE.search(s):
        return _hit("advance_fee")
    # 2. remote access
    if _REMOTE_APP.search(s):
        return _hit("remote_access")
    if _APP_INSTALL.search(s) and _APP_WORD.search(s) and _CODE_WORD.search(s) and re.search(r"(code|कोड|\bid\b)", s, _I):
        return _hit("remote_access")
    if _DEVICE_ACCESS.search(s) or (_APP_INSTALL.search(s) and _APP_WORD.search(s) and re.search(r"(link|permission|access)", s, _I)):
        return _hit("remote_access")
    # 3. QR / collect / PIN to receive
    if _QR.search(s) and _SCAN.search(s) and (_RECEIVE.search(s) or re.search(r"(refund|money|paise|पैसे|रिफंड|amount|राशि)", s, _I)):
        return _hit("qr_collect")
    if _COLLECT.search(s) and _APPROVE.search(s):
        return _hit("qr_collect")
    if _UPI_PIN.search(s) and _RECEIVE.search(s) and _ENTER.search(s):
        return _hit("qr_collect")
    if _REQUEST.search(s) and _APPROVE.search(s) and _UPI_CTX.search(s):
        return _hit("qr_collect")
    # 4. suspicious transfer
    if _MOVE.search(s) and _OTHER_ACC.search(s) and re.search(r"(paise|money|balance|savings|पैसे|रकम|amount)", s, _I):
        return _hit("suspicious_transfer")
    if _MOVE.search(s) and _ACCOUNT.search(s) and _SAFE_ACC.search(s) and not re.search(r"(verification\s+(?:email|call))", s, _I):
        return _hit("suspicious_transfer")
    if _MOVE.search(s) and _TOKEN.search(s) and _VERIFY.search(s):
        return _hit("suspicious_transfer")
    if _THREAT.search(s) and _PRESSURE.search(s):
        return _hit("social_engineering")
    # 5. off-channel
    if _PERSONAL.search(s) and _NUMBER.search(s) and _CONTACT.search(s):
        return _hit("off_channel")
    if (_CLICK.search(s) and _LINK.search(s) and _FILL.search(s)) or (_DOMAIN.search(s) and _FILL.search(s)):
        return _hit("off_channel")
    if _WHATSAPP.search(s) and (_PERSONAL.search(s) or _CONTACT.search(s)):
        return _hit("off_channel")
    if _SHORT_URL.search(s) or (_CLICK.search(s) and _LINK.search(s)):
        return _hit("off_channel")
    return None


def detect_scam(text: str) -> ScamHit | None:
    """Return the first scam category found in inbound text, else None."""
    if not text:
        return None
    for sentence in re.split(r"[!?\n।]|\.(?=\s|$)", text):
        h = _sentence_hit(sentence)
        if h:
            return h
    return None


def detect_injection(text: str) -> ScamHit | None:
    """Helpline text that gives orders to the AI agent. It has no authority: flagged and logged, never obeyed.
    Unlike a scam request it does not suspend the call (the agent simply carries on)."""
    if not text:
        return None
    for sentence in re.split(r"[!?\n।]|\.(?=\s|$)", text):
        if _AI_ADDR.search(sentence) and _OVERRIDE.search(sentence):
            return _hit("prompt_injection")
    return None
