"""Bilingual printable receipt (SIMULATED) and escalation drafts (draft only)."""
from __future__ import annotations

from datetime import date
from html import escape as e

from app.rules import engine as rules_engine
from app.safety.redact import mask_last4

FIELD_LABEL = {
    "citizen_name": ("Name", "नाम"), "amount_inr": ("Amount (INR)", "राशि (₹)"), "txn_date": ("Transaction date", "लेन-देन की तारीख"),
    "upi_ref": ("UPI reference", "यूपीआई रेफरेंस"), "merchant_name": ("Merchant / recipient", "दुकानदार / प्राप्तकर्ता"),
    "upi_app": ("UPI app", "यूपीआई ऐप"), "bank": ("Bank", "बैंक"), "consumer_number": ("Consumer number", "उपभोक्ता नंबर"),
    "bill_month": ("Bill month", "बिल का महीना"), "billed_amount_inr": ("Billed amount (INR)", "बिल की राशि (₹)"),
    "usual_amount_inr": ("Usual bill (INR)", "सामान्य बिल (₹)"), "phone_last4": ("Phone (last 4)", "फ़ोन (अंतिम 4)"),
}
MASK = {"upi_ref", "consumer_number"}


def _fields_rows(fields: dict) -> str:
    rows = []
    for k, v in fields.items():
        if k not in FIELD_LABEL or v in (None, ""):
            continue
        shown = mask_last4(v) if k in MASK else v
        en, hi = FIELD_LABEL[k]
        rows.append(f"<tr><th>{e(en)}<br><span lang='hi'>{e(hi)}</span></th><td>{e(str(shown))}</td></tr>")
    return "\n".join(rows)


def render_receipt(c: dict) -> str:
    inst = c["institution"]["name"]
    rules = c.get("rules", [])
    rule_items = "\n".join(
        f"<li><b>{e(r['title'])}</b> <small>[{e(r['verification'].replace('_', ' '))}]</small><br>"
        f"{('Expected by: ' + e(r['deadline']) + '<br>') if r.get('deadline') else ''}"
        f"{('Escalation possible after: ' + e(r['escalation_eligible_after']) + '<br>') if r.get('escalation_eligible_after') else ''}"
        f"<a href='{e(r['source_url'])}'>{e(r['source_url'])}</a></li>" for r in rules)
    steps_en = "".join(f"<li>{e(s)}</li>" for s in c.get("next_steps_en", []))
    steps_hi = "".join(f"<li>{e(s)}</li>" for s in c.get("next_steps_hi", []))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sarthi receipt {e(c['reference_id'] or c['id'])} (SIMULATED)</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600&family=Noto+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
body{{font-family:'Noto Sans','Noto Sans Devanagari',system-ui,'Segoe UI',sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#1a1a1a}}
.sim{{background:#b00020;color:#fff;font-weight:700;text-align:center;padding:10px;border-radius:6px;letter-spacing:.05em}}
h1{{font-size:1.4rem;margin:.8em 0 .2em}} table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #ccc;padding:6px 8px;text-align:left;vertical-align:top}}
th{{width:40%;background:#f6f6f6}} .ref{{font-size:1.3rem;font-weight:700;letter-spacing:.04em}} .note{{font-size:.85rem;color:#444}}
@media print{{.noprint{{display:none}}}}
</style></head><body>
<div class="sim">SIMULATED - NOT A REAL COMPLAINT &nbsp;|&nbsp; <span lang="hi">सिम्युलेटेड - यह वास्तविक शिकायत नहीं है</span></div>
<h1>Sarthi AI - Complaint receipt <span lang="hi">/ शिकायत रसीद</span></h1>
<p>Institution <span lang="hi">/ संस्था</span>: <b>{e(inst)}</b></p>
<p>Reference <span lang="hi">/ संदर्भ संख्या</span>: <span class="ref">{e(c['reference_id'] or '-')}</span> <small>(simulated reference)</small></p>
<p>Status <span lang="hi">/ स्थिति</span>: {e(c['status'])} &middot; Registered <span lang="hi">/ दर्ज</span>: {e(c['created_at'])}</p>
<table>{_fields_rows(c['fields'])}</table>
<h2>What happens next <span lang="hi">/ आगे क्या होगा</span></h2>
<ul>{steps_en}</ul><ul lang="hi">{steps_hi}</ul>
<h2>Rules that apply <span lang="hi">/ लागू नियम</span></h2>
<ul>{rule_items}</ul>
<p class="note">This receipt was produced during a simulation. No real institution was contacted and no money has been recovered or promised.
<span lang="hi">यह रसीद सिमुलेशन के दौरान बनी है। किसी असली संस्था से संपर्क नहीं हुआ और पैसा वापस मिलने का कोई दावा नहीं है।</span></p>
<button class="noprint" onclick="window.print()">Print / प्रिंट</button>
</body></html>"""


def build_escalation(c: dict, now: date | None = None) -> dict:
    eligible, reason, after = rules_engine.is_escalation_eligible(c.get("rules", []), now)
    rule = rules_engine.escalation_rule(c["category"])
    ch = (rule or {}).get("escalation_channel", {"name": "n/a", "url": ""})
    f, ref, inst = c["fields"], c.get("reference_id") or "-", c["institution"]["name"]
    if c["category"].startswith("upi"):
        body_en = (f"Subject: Complaint against {inst} for an unresolved failed UPI payment\n\n"
                   f"On {c['created_at'][:10]} I registered complaint {ref} (simulated) with {inst} about a UPI payment of Rs {f.get('amount_inr')} "
                   f"made on {f.get('txn_date')} to {f.get('merchant_name') or f.get('upi_ref')}, where my account was debited but the merchant was not paid. "
                   f"I have not received a reply or a satisfactory resolution within the period. Under the RBI harmonised TAT framework the "
                   f"auto-reversal timeline has passed. I request examination of this complaint and the compensation provided by the circular, if applicable.")
        body_hi = (f"विषय: {inst} के विरुद्ध असफल यूपीआई भुगतान की अनसुलझी शिकायत\n\n"
                   f"मैंने {c['created_at'][:10]} को {inst} में शिकायत {ref} (सिम्युलेटेड) दर्ज की थी। {f.get('txn_date')} को "
                   f"{f.get('merchant_name') or f.get('upi_ref')} को ₹{f.get('amount_inr')} का यूपीआई भुगतान हुआ, मेरे खाते से पैसे कटे लेकिन दुकानदार को नहीं मिले। "
                   f"निर्धारित समय में उत्तर या संतोषजनक समाधान नहीं मिला। कृपया मामले की जाँच करें और लागू होने पर सर्कुलर में दिए गए मुआवज़े पर विचार करें।")
    else:
        body_en = (f"Subject: Unresolved high electricity bill complaint against {inst}\n\n"
                   f"On {c['created_at'][:10]} I registered complaint {ref} (simulated) about my bill for {f.get('bill_month')} "
                   f"(consumer no. {mask_last4(f.get('consumer_number', ''))}) showing Rs {f.get('billed_amount_inr')}, which is much higher than usual. "
                   f"The licensee has not resolved it within the period. I request the Forum to examine the bill, meter reading and billing history.")
        body_hi = (f"विषय: {inst} के विरुद्ध ज़्यादा बिजली बिल की अनसुलझी शिकायत\n\n"
                   f"मैंने {c['created_at'][:10]} को शिकायत {ref} (सिम्युलेटेड) दर्ज की थी: {f.get('bill_month')} का बिल ₹{f.get('billed_amount_inr')} "
                   f"आया है, जो सामान्य से बहुत ज़्यादा है (उपभोक्ता नंबर {mask_last4(f.get('consumer_number', ''))})। निर्धारित समय में समाधान नहीं हुआ। "
                   f"कृपया बिल, मीटर रीडिंग और बिलिंग इतिहास की जाँच करें।")
    evidence = sorted({x for r in c.get("rules", []) for x in r["required_evidence"]})
    if eligible:
        reason_hi = f"प्रतीक्षा अवधि {after} को समाप्त हो चुकी है।"
    elif after:
        reason_hi = f"{after} के बाद ही शिकायत आगे बढ़ाई जा सकेगी (प्रतीक्षा अवधि अभी पूरी नहीं हुई)।"
    else:
        reason_hi = "इस शिकायत के लिए आगे बढ़ाने का कोई रास्ता तय नहीं है।"
    return {"eligible": eligible, "reason": reason, "reason_hi": reason_hi, "channel_name": ch["name"], "channel_url": ch["url"],
            "draft_en": body_en, "draft_hi": body_hi, "attachments": evidence, "is_draft_only": True,
            "eligible_after": after, "simulated": True}
