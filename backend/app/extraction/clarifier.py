"""Clarifier (one short question per turn), bilingual readback, correction merge."""
from __future__ import annotations

import os
import re

from app.hi import inst_hi
from app.i18n import en_base, regional
from app.i18n.messages import t as msg
from app.extraction.rules import REQUIRED, missing_fields
from app.models import ComplaintDraft, Institution, Session

INSTITUTIONS = {
    "upi": Institution(id="sahyog_bank", name="Sahyog Bank (Simulated)", simulated=True),
    "elec": Institution(id="gorakh_vidyut", name="Gorakh Vidyut Seva (Simulated)", simulated=True),
    "testline": Institution(id="team_testline", name="Sarthi Team Test Helpline (Simulated)", simulated=True),
}
SCENARIO_FOR = {"upi_failed_merchant": "bank_upi", "upi_failed_p2p": "bank_upi", "electricity_bill_high": "electricity_bill"}

Q = {
    "amount_inr": ("How much was the payment, in rupees?", "कितने रुपये का भुगतान था?"),
    "txn_date": ("On which date did it happen?", "यह किस तारीख को हुआ था?"),
    "merchant_name|upi_ref": ("What is the merchant's name, or the UPI reference number?", "दुकानदार का नाम या यूपीआई रेफरेंस नंबर क्या है?"),
    "bank": ("Which bank account was debited?", "किस बैंक खाते से पैसे कटे?"),
    "consumer_number": ("What is your electricity consumer number?", "आपका बिजली उपभोक्ता नंबर क्या है?"),
    "bill_month": ("Which month is the bill for?", "यह बिल किस महीने का है?"),
    "billed_amount_inr": ("What amount is shown on the bill, in rupees?", "बिल पर कितनी राशि दिखाई गई है?"),
    "category": ("Is this about a failed UPI payment or a high electricity bill?",
                 "क्या यह फेल हुए यूपीआई भुगतान के बारे में है या ज़्यादा बिजली बिल के बारे में?"),
}
LABEL = {
    "amount_inr": ("amount", "राशि"), "txn_date": ("date", "तारीख"), "merchant_name": ("merchant", "दुकानदार"),
    "upi_ref": ("UPI reference", "यूपीआई रेफरेंस"), "bank": ("bank", "बैंक"), "upi_app": ("UPI app", "यूपीआई ऐप"),
    "consumer_number": ("consumer number", "उपभोक्ता नंबर"), "bill_month": ("bill month", "बिल का महीना"),
    "billed_amount_inr": ("billed amount", "बिल की राशि"), "usual_amount_inr": ("usual bill", "सामान्य बिल"),
    "citizen_name": ("name", "नाम"),
}


def question(field: str, language: str) -> str:
    if regional(language) and (q := msg(f"q.{field}", language)):
        return q
    return Q[field][0 if en_base(language) else 1]


def _fmt_date(v) -> str:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(v or ""))
    return f"{int(m.group(3))}/{int(m.group(2))}/{m.group(1)}" if m else str(v or "—")


def summary_local(category: str, f: dict, language: str) -> str | None:
    """Summary in a regional language from the catalog (numbers and dates in digits). None if not available."""
    amt = lambda k: _inr(f.get(k))
    if category.startswith("upi"):
        return msg("summary.upi", language, date=_fmt_date(f.get("txn_date")), who=f.get("merchant_name") or f.get("upi_ref") or "—",
                   amount=amt("amount_inr"), bank=f.get("bank") or "")
    if category.startswith("electricity"):
        usual = msg("summary.usual", language, usual=amt("usual_amount_inr")) if f.get("usual_amount_inr") else ""
        return msg("summary.elec", language, consumer=f.get("consumer_number", "—"), month=f.get("bill_month", "—"),
                   amount=amt("billed_amount_inr"), usual=usual or "")
    return None


def _inr(v) -> str:
    if v in (None, ""):
        return "—"
    from app.workflow.consent import _display
    return _display("amount_inr", v)[0]


def institution_for(category: str) -> Institution | None:
    if category.startswith("upi"):
        # optional team test helpline: consent then names it as the destination, so nothing is sent anywhere unnamed
        return INSTITUTIONS["testline"] if os.environ.get("SARTHI_TRANSPORT") == "testline" else INSTITUTIONS["upi"]
    if category.startswith("electricity"):
        return INSTITUTIONS["elec"]
    return None


def summary(category: str, f: dict) -> tuple[str, str]:
    amt = lambda k: f"₹{int(f[k]):,}" if f.get(k) not in (None, "") else "—"
    if category.startswith("upi"):
        who_en = f.get("merchant_name") or (f"UPI ref {f['upi_ref']}" if f.get("upi_ref") else "the merchant")
        en = (f"A UPI payment of {amt('amount_inr')} on {f.get('txn_date', '—')} to {who_en} failed after money was debited"
              f" from your {f.get('bank', 'bank')} account.")
        who_hi = f.get("merchant_name") or (f"यूपीआई रेफरेंस {f['upi_ref']}" if f.get("upi_ref") else "दुकानदार")
        hi = (f"{f.get('txn_date', '—')} को {who_hi} को किया गया {amt('amount_inr')} का यूपीआई भुगतान फेल हो गया, "
              f"जबकि आपके {inst_hi(f.get('bank')) or 'बैंक'} खाते से पैसे कट गए।")
        return en, hi
    if category.startswith("electricity"):
        extra_en = f" (usually about {amt('usual_amount_inr')})" if f.get("usual_amount_inr") else ""
        extra_hi = f" (सामान्यतः लगभग {amt('usual_amount_inr')})" if f.get("usual_amount_inr") else ""
        return (f"Your electricity bill for {f.get('bill_month', '—')} (consumer no. {f.get('consumer_number', '—')}) shows "
                f"{amt('billed_amount_inr')}{extra_en}, which you believe is too high.",
                f"उपभोक्ता नंबर {f.get('consumer_number', '—')} का {f.get('bill_month', '—')} का बिजली बिल {amt('billed_amount_inr')} "
                f"आया है{extra_hi}, जो आपके अनुसार ज़्यादा है।")
    return "", ""


def readback(draft: ComplaintDraft, language: str) -> str:
    if regional(language):
        summ = summary_local(draft.category, draft.fields, language)
        inst = draft.institution.name.replace(" (Simulated)", "") if draft.institution else ""
        if summ and (txt := msg("readback", language, summary=summ, inst=inst)):
            return txt
        language = "en" if en_base(language) else "hi"
    inst = draft.institution.name if draft.institution else ""
    if language == "hi":
        return (f"मैंने यह समझा: {draft.summary_hi} मैं {inst_hi(inst)} की सिम्युलेटेड हेल्पलाइन पर शिकायत दर्ज करूँगा। "
                "क्या यह सही है? ठीक हो तो 'स्वीकृत करें' बटन दबाइए, या बताइए क्या बदलना है।")
    return (f"Here is what I understood: {draft.summary_en} I will register a complaint on the simulated helpline of {inst}. "
            "Is this correct? Press Approve to confirm, or tell me what to change.")


def change_note(before: dict, after: dict, language: str) -> str:
    """Spoken confirmation of what a correction changed, e.g. 'Amount changed from ₹20,000 to ₹2,000.'"""
    from app.workflow.consent import _display, spoken_label  # local import: consent imports receipts, which import rules
    from app.receipts.receipt import FIELD_LABEL
    parts = []
    for k in sorted(set(after) | set(before)):
        old, new = before.get(k), after.get(k)
        if old in (None, "") or new in (None, "") or old == new or k not in FIELD_LABEL:
            continue
        o, n = _display(k, old), _display(k, new)
        if regional(language) and (lbl := msg(f"label.{k}", language)):
            parts.append(msg("change", language, label=lbl, old=o[0], new=n[0]))
        elif language == "hi" or (regional(language) and not en_base(language)):
            parts.append(f"{spoken_label(FIELD_LABEL[k][1])} {o[1]} से बदलकर {n[1]} किया।")
        else:
            parts.append(f"{spoken_label(FIELD_LABEL[k][0])} changed from {o[0]} to {n[0]}.")
    return " ".join(parts)


def apply_extraction(session: Session, result: dict) -> tuple[bool, bool]:
    """Merge extraction into the session draft. Returns (changed, category_changed). Caller bumps version."""
    draft = session.complaint or ComplaintDraft()
    session.complaint = draft
    override = result.get("correction") or session.state in ("confirming", "consented")
    changed = False
    new_cat = result.get("category", "unknown")
    cat_changed = False
    if new_cat != "unknown" and new_cat != draft.category and (draft.category == "unknown" or override):
        draft.category, cat_changed, changed = new_cat, True, True
        draft.institution = institution_for(new_cat)
    for k, v in (result.get("fields") or {}).items():
        if v in (None, ""):
            continue
        if k not in draft.fields or (draft.fields[k] != v and override):
            if draft.fields.get(k) != v:
                draft.fields[k] = v
                changed = True
    if draft.category != "unknown":
        draft.institution = draft.institution or institution_for(draft.category)
    draft.summary_en, draft.summary_hi = summary(draft.category, draft.fields)
    session.missing_fields = missing_fields(draft.category, draft.fields) if draft.category != "unknown" else ["category"]
    return changed, cat_changed
