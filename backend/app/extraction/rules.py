"""RuleExtractor: regex + lexicon extraction for Hindi (Devanagari), Hinglish, English, and 10 regional languages via script normalisation."""
from __future__ import annotations

import re
from datetime import date, timedelta

from app.extraction import lexicon as L
from app.i18n import to_devanagari

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
REQUIRED = {
    "upi_failed_merchant": ["amount_inr", "txn_date", "merchant_name|upi_ref", "bank"],
    "upi_failed_p2p": ["amount_inr", "txn_date", "merchant_name|upi_ref", "bank"],
    "electricity_bill_high": ["consumer_number", "bill_month", "billed_amount_inr"],
}
CORRECTION = re.compile(r"(?:^|[\s,.!])(nahin|nahi|nhi|nope|no|galat|wrong|actually|sorry|correction|नहीं|गलत|दरअसल|नही)(?=[\s,.!]|$)|\b(tha|thi|था|थी)\b", re.I)
STOP = {"a", "an", "the", "at", "to", "from", "in", "on", "of", "my", "mera", "meri", "mere", "ko", "par", "pe", "se", "ka", "ki", "ke", "ne", "ek",
        "is", "was", "hai", "tha", "thi", "ye", "yeh", "wo", "woh", "paid", "payment", "kiya", "kia", "ki", "की", "का", "के", "को", "पर", "से", "में",
        "kal", "parso", "aaj", "yesterday", "today", "कल", "परसों", "आज", "पेमेंट", "भुगतान", "upi", "यूपीआई", "not", "failed", "fail", "फेल", "रुपये",
        "मैंने", "एक", "है", "था", "और", "aur", "and", "for", "with", "बैंक", "bank", "tha.", "maine", "मेरा", "मेरी", "मेरे", "यह", "वह", "ye", "us", "uss"}
CONNECT = {"ki", "ka", "ke", "की", "का", "के", "&", "and"}
SHOP_WORDS = {"store", "stores", "mart", "kirana", "restaurant", "cafe", "shop", "bhandar", "medical", "pharmacy", "bazaar", "traders", "hotel",
              "dhaba", "dukan", "स्टोर", "मार्ट", "किराना", "रेस्टोरेंट", "दुकान", "भंडार", "मेडिकल", "होटल", "ढाबा", "सुपरमार्केट", "petrol", "pump"}
BRANDS = {"swiggy": "Swiggy", "zomato": "Zomato", "amazon": "Amazon", "flipkart": "Flipkart", "bigbasket": "BigBasket", "irctc": "IRCTC",
          "स्विगी": "Swiggy", "ज़ोमैटो": "Zomato", "जोमैटो": "Zomato", "अमेज़न": "Amazon", "फ्लिपकार्ट": "Flipkart"}
UNIT_AFTER = {"din", "days", "day", "mahine", "महीने", "hafte", "हफ्ते", "ghante", "घंटे", "baje", "बजे", "pm", "am", "minute", "mins", "saal", "years", "units", "यूनिट", "दिन", "बार"}
USUAL = re.compile(r"usual|normal|average|aam|aksar|pehle|pichhle|hamesha|typically|generally|आमतौर|आम तौर|हमेशा|पहले|अक्सर|सामान्य|औसत|आता है|aata|aati", re.I)


NEGATORS = {"nahi", "nahin", "nhi", "nahiin", "not", "नहीं", "नही"}


NEGATORS |= L.REGIONAL_NEG


def norm(text: str) -> str:
    t = to_devanagari(text)  # Gurmukhi, Bengali, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam -> Devanagari (matching only)
    t = t.translate(DEV_DIGITS)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    t = t.replace("₹", " ₹ ")
    return t


def _tokens(t: str) -> list[str]:
    return re.findall(r"[\wऀ-ॿ₹./@&-]+|[^\s\w]", t, flags=re.U)


def _clean(tok: str) -> str:
    return tok.strip(".,;:!?").lower() if tok not in ("₹", "रु.") else tok


def _num_value(tok: str):
    """Return ('n', value) / ('m', mult) / None."""
    c = _clean(tok)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(k|lakh|lac|l|cr)?", c)
    if m:
        v = float(m.group(1))
        suf = m.group(2)
        if suf == "k":
            return [("n", v), ("m", 1000)]
        if suf in ("lakh", "lac", "l"):
            return [("n", v), ("m", 100000)]
        if suf == "cr":
            return [("n", v), ("m", 10_000_000)]
        return [("n", v)]
    if c in L.MULT and c != "k":
        return [("m", L.MULT[c])]
    if c in L.NUM:
        return [("n", L.NUM[c])]
    return None


def _eval(parts: list[tuple[str, float]]) -> float:
    total, cur = 0.0, 0.0
    for kind, v in parts:
        if kind == "n":
            cur += v
        elif v == 100:
            cur = (cur or 1) * 100
        else:
            total += (cur or 1) * v
            cur = 0
    return total + cur


def _number_runs(toks: list[str]) -> list[dict]:
    runs, i = [], 0
    while i < len(toks):
        parts, j, words = [], i, 0
        while j < len(toks):
            nv = _num_value(toks[j])
            if not nv:
                break
            if parts and nv[0][0] == "n" and parts[-1][0] == "n" and re.fullmatch(r"\d+(?:\.\d+)?", _clean(toks[j])) \
                    and re.fullmatch(r"\d+(?:\.\d+)?", _clean(toks[j - 1])):
                break  # two plain digit tokens are separate numbers
            parts += nv
            words += not re.fullmatch(r"[\d.]+(k|lakh|lac|l|cr)?", _clean(toks[j]))
            j += 1
        if parts:
            raw = " ".join(toks[i:j])
            runs.append({"s": i, "e": j, "value": _eval(parts), "raw": raw, "words": words > 0,
                         "mult": any(k == "m" for k, _ in parts), "digits": re.sub(r"\D", "", raw) if re.fullmatch(r"[\d\s]+", raw) else ""})
            i = j
        else:
            i += 1
    return runs


def _month_of(tok: str):
    c = _clean(tok)
    return L.MONTHS.get(c)


def _mk_date(d: int, m: int, y: int | None, today: date) -> date | None:
    try:
        if y is None:
            y = today.year
            dt = date(y, m, d)
            if dt > today:
                dt = date(y - 1, m, d)
            return dt
        if y < 100:
            y += 2000
        return date(y, m, d)
    except ValueError:
        return None


def parse_dates(toks: list[str], today: date) -> list[dict]:
    """Return [{'s','e','date'}]; spans are token index ranges consumed."""
    out = []
    n = len(toks)
    for i, tok in enumerate(toks):
        c = _clean(tok)
        rel = L.REL.get(c)
        if rel is not None and not (c in ("kal", "कल") and any(_clean(x) in ("tomorrow",) for x in toks)):
            out.append({"s": i, "e": i + 1, "date": today + timedelta(days=rel)})
            continue
        m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?", c)
        if m:
            d_, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
            dt = _mk_date(d_, mo, int(y) if y else None, today)
            if dt and 1 <= mo <= 12:
                out.append({"s": i, "e": i + 1, "date": dt})
            continue
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", c)
        if m:
            dt = _mk_date(int(m.group(3)), int(m.group(2)), int(m.group(1)), today)
            if dt:
                out.append({"s": i, "e": i + 1, "date": dt})
            continue
        m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?", c)
        if m and i + 1 < n and _month_of(toks[i + 1]):
            d_, mo, j = int(m.group(1)), _month_of(toks[i + 1]), i + 2
            y = None
            if j < n and re.fullmatch(r"(20\d{2})", _clean(toks[j])):
                y, j = int(_clean(toks[j])), j + 1
            dt = _mk_date(d_, mo, y, today)
            if dt:
                out.append({"s": i, "e": j, "date": dt})
            continue
        if _month_of(tok) and i + 1 < n and re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?", _clean(toks[i + 1])) and _clean(tok) not in L.AMBIGUOUS_MONTHS | {"mar"}:
            d_, j = int(re.sub(r"\D", "", _clean(toks[i + 1]))), i + 2
            y = None
            if j < n and re.fullmatch(r"20\d{2}", _clean(toks[j])):
                y, j = int(_clean(toks[j])), j + 1
            dt = _mk_date(d_, _month_of(tok), y, today)
            if dt:
                out.append({"s": i, "e": j, "date": dt})
        m = re.fullmatch(r"(\d+)", c)
        if m and i + 2 < n and _clean(toks[i + 1]) in ("din", "days", "day", "दिन") and _clean(toks[i + 2]) in ("pehle", "पहले", "ago", "pahle"):
            out.append({"s": i, "e": i + 3, "date": today - timedelta(days=int(c))})
    return out


def parse_bill_month(text: str, toks: list[str], today: date) -> str | None:
    low = text.lower()
    if re.search(r"pichle mahine|pichhle mahine|last month|पिछले महीने|पिछले माह", low):
        y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        return f"{y}-{m:02d}"
    if re.search(r"is mahine|this month|इस महीने|iss mahine", low):
        return f"{today.year}-{today.month:02d}"
    for i, tok in enumerate(toks):
        mo = _month_of(tok)
        if mo and _clean(tok) not in L.AMBIGUOUS_MONTHS:
            y = None
            for k in (i + 1, i - 1):
                if 0 <= k < len(toks) and re.fullmatch(r"20\d{2}", _clean(toks[k])):
                    y = int(_clean(toks[k]))
            if y is None:
                y = today.year if mo <= today.month else today.year - 1
            return f"{y}-{mo:02d}"
    return None


def classify_category(text: str, existing: str | None = None) -> str:
    t = text.lower()
    elec = bool(re.search(L.ELEC, t))
    upi = bool(re.search(L.UPI, t))
    if elec and not re.search(r"\bupi\b|यूपीआई|phonepe|paytm|gpay", t):
        return "electricity_bill_high"
    if upi:
        if re.search(L.SHOP, t) or not re.search(L.P2P, t):
            return "upi_failed_merchant"
        return "upi_failed_p2p"
    if re.search(r"\bbill\b|बिल", t):
        return "electricity_bill_high"
    return existing if existing and existing != "unknown" else "unknown"


def _find_merchant(toks: list[str], raw: str) -> str | None:
    m = re.search(r"(?:merchant name(?: is)?|merchant(?: is|:)|dukan(?:dar)? ka naam|दुकान(?:दार)? का नाम|recipient(?: name)?(?: is|:))\s*[:\-]?\s*"
                  r"([A-Za-zऀ-ॿ][\wऀ-ॿ&' -]{1,40}?)(?=\s*(?:[,.;।]|\s(?:ko|ne|par|pe|se|ke|को|पर|से|ka|ki|tha|था|hai|है)\b)|$)", raw, re.I)
    if m:
        return _title(m.group(1).strip())
    for i, tok in enumerate(toks):
        c = _clean(tok)
        if c in SHOP_WORDS and not (i + 1 < len(toks) and _clean(toks[i + 1]) in SHOP_WORDS):
            j, name = i - 1, [tok]
            while j >= 0 and len(name) < 5:
                cj = _clean(toks[j])
                if cj in L.CURRENCY or re.fullmatch(r"[\d.]+", cj) or cj in STOP and cj not in CONNECT:
                    break
                if not re.fullmatch(r"[\wऀ-ॿ&'-]+", toks[j]):
                    break
                name.insert(0, toks[j])
                j -= 1
            while name and _clean(name[0]) in CONNECT:
                name.pop(0)
            if len(name) >= 2 or c in {"petrol", "pump"}:
                return _title(" ".join(name))
    for i, tok in enumerate(toks):
        if _clean(tok) in BRANDS:
            return BRANDS[_clean(tok)]
    return None


def _title(s: str) -> str:
    return s.title() if s.islower() or s.isupper() else s


_BANKS = [  # (regex over raw text, canonical name). Routing still goes to the simulated Sahyog Bank by category.
    (r"state\s*bank(?:\s*of\s*india)?|\bsbi\b|एसबीआई|स्टेट\s*बैंक(?:\s*ऑफ\s*इंडिया)?", "State Bank of India (SBI)"),
    (r"\bhdfc\b|एचडीएफसी", "HDFC Bank"), (r"\bicici\b|आईसीआईसीआई", "ICICI Bank"), (r"\baxis\b|एक्सिस|एक्सीस", "Axis Bank"),
    (r"\bkotak\b|कोटक", "Kotak Mahindra Bank"), (r"\bpnb\b|punjab\s*national|पीएनबी|पंजाब\s*नेशनल", "Punjab National Bank"),
    (r"bank\s*of\s*baroda|\bbob\s*(?:bank|account|khata|khate)|बैंक\s*ऑफ\s*बड़ौदा|बैंक\s*ऑफ\s*बड़ोदा|बड़ौदा", "Bank of Baroda"),
    (r"canara|केनरा|कैनरा", "Canara Bank"), (r"union\s*bank|यूनियन\s*बैंक", "Union Bank of India"),
    (r"bank\s*of\s*india|\bboi\s*(?:bank|account|khata|khate)|बैंक\s*ऑफ\s*इंडिया", "Bank of India"),
    (r"\bidbi\b|आईडीबीआई", "IDBI Bank"), (r"indusind|इंडसइंड", "IndusInd Bank"), (r"\byes\s*bank\b|यस\s*बैंक", "Yes Bank"),
    (r"\bidfc\b|आईडीएफसी", "IDFC FIRST Bank"), (r"federal\s*bank|फेडरल", "Federal Bank"), (r"\brbl\b", "RBL Bank"),
    (r"bandhan|बंधन", "Bandhan Bank"), (r"indian\s*bank|इंडियन\s*बैंक", "Indian Bank"), (r"central\s*bank|सेंट्रल\s*बैंक", "Central Bank of India"),
    (r"\bpaytm\s*payments?\s*bank|पेटीएम\s*पेमेंट्स?\s*बैंक", "Paytm Payments Bank"), (r"\bippb\b|india\s*post\s*payments?\s*bank|पोस्ट\s*ऑफिस", "India Post Payments Bank"),
    (r"\bsahyog\b|सहयोग", "Sahyog Bank"),
]
_BANK_NOT_NAME = {"mere", "mera", "meri", "my", "bank", "banks", "savings", "saving", "salary", "current", "joint", "the", "apne", "apna", "apni", "is", "us",
                  "iss", "uss", "wale", "wala", "wali", "ke", "ka", "ki", "se", "same", "dusre", "doosre", "another", "other", "this", "that", "mere", "in", "of",
                  "ek", "one", "upi", "debit", "credit", "wallet", "linked", "phonepe", "paytm", "gpay", "new", "old", "naye", "purane", "मेरे", "मेरा", "मेरी", "अपने", "अपना", "इस", "उस", "एक", "बचत", "सैलरी", "करंट", "वाले", "वाला"}


def _find_bank(raw: str) -> str | None:
    for pat, name in _BANKS:
        if re.search(pat, raw, re.I):
            return name
    m = re.search(r"([A-Za-z][A-Za-z&]+|[ऀ-ॿ]+)\s+(?:bank\s+)?(?:account|acct|a/c|khata|khate|khaate|खाते|खाता|अकाउंट)(?![A-Za-zऀ-ॿ])", raw, re.I)
    if m and m.group(1).lower() not in _BANK_NOT_NAME and m.group(1).lower() not in STOP and len(m.group(1)) > 1:
        name = m.group(1)
        return _title(name) + (" Bank" if name.isascii() else " बैंक")
    return _find_bank_generic(raw)


def _find_bank_generic(raw: str) -> str | None:
    m = re.search(r"\b([A-Za-z][\w&]+(?:\s[A-Za-z][\w&]+)?)\s+bank\b", raw, re.I)
    if m:
        words = [w for w in m.group(1).split() if w.lower() not in STOP and w.lower() not in {"my", "the", "of", "in", "ka"}]
        if words:
            return _title(" ".join(words)) + " Bank"
    m = re.search(r"([ऀ-ॿ]+)\s*बैंक", raw)
    if m and m.group(1) not in STOP:
        return m.group(1) + " बैंक"
    m = re.search(r"\b(sahyog)\b|सहयोग", raw, re.I)
    if m:
        return "Sahyog Bank"
    return None


def _find_name(raw: str) -> str | None:
    m = re.search(r"(?:my name is|mera naam|mera name|मेरा नाम|naam hai|name\s*[:=])\s*([A-Za-zऀ-ॿ]+(?:\s[A-Za-zऀ-ॿ]+){0,2})", raw, re.I)
    if not m:
        return None
    words = []
    for w in m.group(1).split():
        if w.lower() in STOP | {"hoon", "hun", "हूँ", "हूं", "and", "aur", "main", "mai", "मैं"}:
            break
        words.append(w)
    return _title(" ".join(words)) if words else None


def extract(text: str, expecting: str | None = None, today: date | None = None, existing_category: str | None = None) -> dict:
    today = today or date.today()
    raw = norm(text)
    toks = _tokens(raw)
    fields: dict = {}
    category = classify_category(raw, existing_category)
    if expecting == "category" and category == "unknown":
        category = "unknown"

    # dates ---------------------------------------------------------------
    dates = parse_dates(toks, today)
    consumed: set[int] = set()
    for d in dates:
        consumed.update(range(d["s"], d["e"]))
    is_elec = category == "electricity_bill_high" or (expecting in ("bill_month", "consumer_number", "billed_amount_inr", "usual_amount_inr"))
    if is_elec:
        bm = parse_bill_month(raw, toks, today)
        if bm:
            fields["bill_month"] = bm
        if bm and not re.search(r"\d", raw.replace(bm, "")):
            pass
    if dates and not is_elec:
        fields["txn_date"] = dates[0]["date"].isoformat()
    elif dates and expecting == "txn_date":
        fields["txn_date"] = dates[0]["date"].isoformat()
    if is_elec:
        for d in dates:  # a full date in an electricity complaint can still hint at the bill month
            if "bill_month" not in fields:
                fields["bill_month"] = d["date"].strftime("%Y-%m")
        consumed.update(i for i, t in enumerate(toks) if _month_of(t) and _clean(t) not in L.AMBIGUOUS_MONTHS)

    # identifiers -----------------------------------------------------------
    low = raw.lower()
    ids = [(m.group(0), m.start()) for m in re.finditer(r"(?<![\w.])\d{9,16}(?![\w.])", raw)]
    id_spans = set()
    for val, pos in ids:
        ctx = low[max(0, pos - 40):pos]
        if re.search(r"consumer|उपभोक्ता|account no|खाता|connection|कनेक्शन|k number|kno|k no", ctx) or (is_elec and len(val) != 12 and "consumer_number" not in fields) \
                or (is_elec and expecting == "consumer_number"):
            fields.setdefault("consumer_number", val)
        elif len(val) == 10 and val[0] in "6789" and re.search(r"phone|mobile|number|मोबाइल|फोन|call", low):
            fields["phone_last4"] = val[-4:]
        elif len(val) == 12 and not is_elec:
            fields["upi_ref"] = val
        elif len(val) == 12 and is_elec:
            fields.setdefault("consumer_number", val)
        elif len(val) == 10 and val[0] in "6789":
            fields["phone_last4"] = val[-4:]
        elif not is_elec:
            fields.setdefault("upi_ref", val)
        else:
            fields.setdefault("consumer_number", val)
        id_spans.add(val)
    m = re.search(r"(?:utr|upi ref(?:erence)?(?: no\.?| number)?|ref(?:erence)?(?: no\.?| number)?|transaction id)\s*[:#-]?\s*([A-Za-z0-9]{8,22})\b", raw, re.I)
    if m and not is_elec and re.search(r"\d", m.group(1)):
        fields["upi_ref"] = m.group(1)
        id_spans.add(m.group(1))
    if expecting == "consumer_number" and "consumer_number" not in fields:
        m = re.search(r"\d[\d\s-]{3,}\d", raw)
        if m:
            fields["consumer_number"] = re.sub(r"\D", "", m.group(0))
            id_spans.add(fields["consumer_number"])
    elif is_elec and "consumer_number" not in fields:
        m = re.search(r"(?:consumer|उपभोक्ता)[^\d]{0,25}(\d{5,8})\b", raw, re.I)
        if m:
            fields["consumer_number"] = m.group(1)
            id_spans.add(m.group(1))

    # amounts ---------------------------------------------------------------
    runs = []
    for r in _number_runs(toks):
        if any(i in consumed for i in range(r["s"], r["e"])):
            continue
        if r["digits"] and (r["digits"] in id_spans or len(r["digits"]) >= 9):
            continue
        if r["value"] <= 0:
            continue
        nxt = _clean(toks[r["e"]]) if r["e"] < len(toks) else ""
        prv = _clean(toks[r["s"] - 1]) if r["s"] > 0 else ""
        if nxt in UNIT_AFTER and not r["mult"]:
            continue
        if re.fullmatch(r"\d{1,2}", r["digits"] or "x") and nxt in ("tarikh", "तारीख", "th") and not r["mult"]:
            continue
        if not r["mult"] and not r["digits"] is None and r["digits"] and len(r["digits"]) == 4 and prv in ("last", "ending", "aakhri") :
            continue
        cur = prv in L.CURRENCY or nxt in L.CURRENCY
        if r["words"] and not r["digits"] and not r["mult"] and not cur and r["value"] < 100 and expecting not in ("amount_inr", "billed_amount_inr", "usual_amount_inr"):
            continue  # "do", "ek", "char" are common words, not amounts
        lo = r["s"]
        while lo > max(0, r["s"] - 4) and toks[lo - 1] not in ",.;।":
            lo -= 1
        hi = r["e"]
        while hi < min(len(toks), r["e"] + 3) and toks[hi] not in ",.;।":
            hi += 1
        win = " ".join(_clean(t) for t in toks[lo:r["s"]] + toks[r["e"]:hi])
        # "bees hazaar nahi" / "20,000 नहीं" / "not twenty thousand": this amount is being rejected
        after = [_clean(t) for t in toks[r["e"]:r["e"] + 2]]
        if after and after[0] in L.CURRENCY:
            after = after[1:]
        neg = (bool(after) and after[0] in NEGATORS) or prv in ("not", "na")
        r.update(strong=cur or r["mult"] or r["words"], usual=bool(USUAL.search(win)), win=win, negated=neg)
        runs.append(r)
    # Only drop a negated amount when another amount replaces it: "2000 rupaye nahi mile" is the complaint itself.
    if any(r["negated"] for r in runs) and any(not r["negated"] for r in runs):
        runs = [r for r in runs if not r["negated"]]
    amount_expect = expecting in ("amount_inr", "billed_amount_inr", "usual_amount_inr")
    if runs:
        strong = [r for r in runs if r["strong"]] or runs
        if is_elec:
            usual = [r for r in runs if r["usual"]]
            billed = [r for r in strong if not r["usual"]] or [r for r in runs if not r["usual"]]
            if expecting == "usual_amount_inr" and runs:
                fields["usual_amount_inr"] = int(runs[0]["value"])
            else:
                if billed:
                    fields["billed_amount_inr"] = int(billed[0]["value"])
                if usual:
                    fields["usual_amount_inr"] = int(usual[0]["value"])
        else:
            pick = [r for r in strong if not r["usual"]] or strong
            fields["amount_inr"] = int(pick[0]["value"])
    # bare-answer parsing -----------------------------------------------------
    if expecting == "txn_date" and "txn_date" not in fields:
        pass
    if expecting == "bill_month" and "bill_month" not in fields:
        m = re.fullmatch(r"\s*(\d{1,2})[/-](20\d{2})\s*", raw)
        if m:
            fields["bill_month"] = f"{m.group(2)}-{int(m.group(1)):02d}"
    # entities ------------------------------------------------------------------
    if not is_elec:
        mer = _find_merchant(toks, raw)
        if mer:
            fields["merchant_name"] = mer
        elif expecting == "merchant_name":
            s = re.sub(r"^(it was|woh|wo|the merchant was|it's|merchant)\s+", "", raw.strip(" .!"), flags=re.I)
            if s and not re.fullmatch(r"[\d\s]+", s) and len(s) < 60:
                fields["merchant_name"] = _title(s)
        # speech recognisers write "फ़ोन पे" (nukta, decomposed or precomposed) as often as "फोनपे"
        low_plain = low.replace("़", "").replace("फ़", "फ").replace("ज़", "ज")
        for key, app in L.UPI_APPS.items():
            if key in low or key in low_plain:
                fields["upi_app"] = app
                break
        bank = _find_bank(raw)
        if bank:
            fields["bank"] = bank
        elif expecting == "bank":
            s = re.sub(r"\b(bank|mera|my|hai|ka|ki|is|it's|the)\b|बैंक|मेरा|है", " ", raw, flags=re.I).strip(" .!,")
            s = re.sub(r"\s+", " ", s)
            if s and len(s) < 40 and not re.search(r"\d", s):
                fields["bank"] = _title(s) + " Bank"
    nm = _find_name(raw)
    if nm:
        fields["citizen_name"] = nm
    if category == "unknown" and fields.keys() & {"consumer_number", "bill_month"} and expecting != "category":
        category = "electricity_bill_high"
    if category == "unknown" and expecting and expecting in ("amount_inr", "txn_date", "merchant_name", "bank"):
        category = existing_category or "unknown"
    return {"category": category, "fields": fields, "correction": bool(CORRECTION.search(raw)), "provider": "rules"}


def missing_fields(category: str, fields: dict) -> list[str]:
    out = []
    for req in REQUIRED.get(category, []):
        if not any(fields.get(k) not in (None, "") for k in req.split("|")):
            out.append(req)
    return out
