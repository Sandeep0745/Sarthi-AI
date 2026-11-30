from datetime import date

from app.receipts.receipt import build_escalation, render_receipt
from app.rules import engine

REG = "2026-11-28T10:00:00+00:00"


def by_id(rules):
    return {r["rule_id"]: r for r in rules}


def test_merchant_t_plus_5_vs_p2p_t_plus_1():
    f = {"txn_date": "2026-11-23"}  # Monday
    m = by_id(engine.evaluate("upi_failed_merchant", f, REG))["rbi_tat_upi_merchant"]
    p = by_id(engine.evaluate("upi_failed_p2p", f, REG))["rbi_tat_upi_p2p"]
    assert m["deadline"] == "2026-11-30" and p["deadline"] == "2026-11-24"
    assert m["verification"] == p["verification"] == "verified"
    assert "100" in m["explanation_en"] and "recovered" in m["explanation_en"]


def test_business_day_weekend_skip():
    assert engine.add_days(date(2026, 11, 27), 1, "business") == date(2026, 11, 30)  # Fri + 1 -> Mon
    assert engine.add_days(date(2026, 11, 27), 5, "business") == date(2026, 12, 4)


def test_ombudsman_30_days_boundary():
    rules = engine.evaluate("upi_failed_merchant", {"txn_date": "2026-11-23"}, REG)
    o = by_id(rules)["rbi_integrated_ombudsman"]
    assert o["escalation_eligible_after"] == "2026-12-28"
    assert engine.is_escalation_eligible(rules, date(2026, 12, 28))[0] is False
    assert engine.is_escalation_eligible(rules, date(2026, 12, 29))[0] is True
    assert engine.is_escalation_eligible(rules, date(2026, 12, 1))[2] == "2026-12-28"


def test_electricity_rules_flagged_unverified_with_sources():
    rules = engine.evaluate("electricity_bill_high", {"bill_month": "2026-10"}, REG)
    assert rules and all(r["verification"] == "needs_verification" for r in rules)
    assert all(r["source_url"].startswith("https://") for r in rules)
    assert engine.escalation_rule("electricity_bill_high")["escalation_channel"]["name"]


def _complaint(category="upi_failed_merchant", fields=None):
    fields = fields or {"amount_inr": 20000, "txn_date": "2026-11-23", "merchant_name": "Sharma Kirana Store", "upi_ref": "123456789012", "bank": "Sahyog Bank"}
    return {"id": "cmp_1", "session_id": "s", "category": category, "institution": {"id": "sahyog_bank", "name": "Sahyog Bank (Simulated)", "simulated": True},
            "status": "registered", "reference_id": "SIMBANK-UPI-2026-123456", "reference_simulated": True, "fields": fields, "created_at": REG,
            "updated_at": REG, "history": [], "rules": engine.evaluate(category, fields, REG), "next_steps_en": ["a"], "next_steps_hi": ["ख"]}


def test_receipt_is_simulated_bilingual_and_masks_identifiers():
    html = render_receipt(_complaint())
    assert "SIMULATED" in html and "सिम्युलेटेड" in html and "fonts.googleapis.com" in html and "Noto Sans Devanagari" in html
    assert "123456789012" not in html and "9012" in html
    assert "SIMBANK-UPI-2026-123456" in html and "recovered" in html


def test_escalation_draft_only_and_gated():
    c = _complaint()
    early = build_escalation(c, date(2026, 12, 1))
    assert early["eligible"] is False and early["is_draft_only"] is True
    late = build_escalation(c, date(2026, 12, 29))
    assert late["eligible"] and late["is_draft_only"] and "cms.rbi.org.in" in late["channel_url"]
    assert late["draft_en"] and late["draft_hi"] and "123456789012" not in late["draft_en"]
