from datetime import date

import pytest

from app.extraction.rules import extract, missing_fields
from app.extraction import clarifier
from app.models import Session

T = date(2026, 11, 28)


def ex(text, **kw):
    return extract(text, today=T, **kw)


@pytest.mark.parametrize("text,amount", [
    ("मेरा बीस हज़ार रुपये का यूपीआई पेमेंट फेल हो गया", 20000),
    ("mera 20k ka UPI payment fail ho gaya", 20000),
    ("I paid ₹20,000 via UPI and it failed", 20000),
    ("paanch hazaar rupaye ka payment UPI se kata", 5000),
    ("twenty thousand rupees UPI payment failed", 20000),
    ("UPI payment of Rs 1,50,000 failed", 150000),
    ("dedh hazaar rupaye ka upi payment fail", 1500),
    ("2 lakh ka UPI transaction fail ho gaya", 200000),
    ("पच्चीस सौ रुपये का भुगतान यूपीआई से कटा", 2500),
])
def test_amounts(text, amount):
    r = ex(text)
    assert r["category"].startswith("upi")
    assert r["fields"]["amount_inr"] == amount


@pytest.mark.parametrize("text,iso", [
    ("UPI payment failed kal 500 rupaye", "2026-11-27"),
    ("UPI payment failed parso 500 rupaye", "2026-11-26"),
    ("UPI payment failed on 12 November, 500 rupees", "2026-11-12"),
    ("UPI payment 500 rupaye 12/11/2026 ko fail", "2026-11-12"),
    ("यूपीआई भुगतान 500 रुपये 5 नवंबर को फेल", "2026-11-05"),
    ("UPI payment failed yesterday for Rs 500", "2026-11-27"),
])
def test_dates(text, iso):
    assert ex(text)["fields"]["txn_date"] == iso


def test_hinglish_full_utterance():
    r = ex("mera 20k ka UPI payment kal Sharma Kirana Store pe fail ho gaya, PhonePe se, Sahyog Bank. UPI ref 123456789012")
    f = r["fields"]
    assert r["category"] == "upi_failed_merchant"
    assert f["amount_inr"] == 20000 and f["merchant_name"] == "Sharma Kirana Store"
    assert f["upi_app"] == "PhonePe" and f["bank"] == "Sahyog Bank" and f["upi_ref"] == "123456789012"


def test_devanagari_full_utterance():
    r = ex("मेरा बीस हज़ार रुपये का यूपीआई पेमेंट कल शर्मा की दुकान पर फेल हो गया, सहयोग बैंक")
    assert r["fields"]["amount_inr"] == 20000 and r["fields"]["txn_date"] == "2026-11-27"
    assert "शर्मा" in r["fields"]["merchant_name"]


def test_indian_name():
    assert ex("mera naam Priya Venkataraman hai, UPI payment fail")["fields"]["citizen_name"] == "Priya Venkataraman"


def test_p2p_category():
    assert ex("maine apne dost ko 3000 rupaye UPI se bheje, paise kat gaye par usko nahi mile")["category"] == "upi_failed_p2p"


def test_electricity_english_and_hindi():
    r = ex("My electricity bill for October is Rs 8,500 but it is usually around 1500. Consumer number 1234567890")
    f = r["fields"]
    assert r["category"] == "electricity_bill_high"
    assert f["billed_amount_inr"] == 8500 and f["usual_amount_inr"] == 1500 and f["consumer_number"] == "1234567890"
    assert f["bill_month"] == "2026-10"
    r = ex("मेरा बिजली बिल ढाई हज़ार रुपये आया है, सामान्य रूप से पंद्रह सौ आता है")
    assert r["fields"]["billed_amount_inr"] == 2500 and r["fields"]["usual_amount_inr"] == 1500


def test_missing_info_and_clarifier_order():
    r = ex("mera UPI payment fail ho gaya")
    miss = missing_fields(r["category"], r["fields"])
    assert miss == ["amount_inr", "txn_date", "merchant_name|upi_ref", "bank"]
    assert "rupees" in clarifier.question(miss[0], "en") and "रुपये" in clarifier.question(miss[0], "hi")


def test_expecting_bare_answers():
    assert ex("Sahyog", expecting="bank", existing_category="upi_failed_merchant")["fields"]["bank"] == "Sahyog Bank"
    assert ex("5000", expecting="amount_inr", existing_category="upi_failed_merchant")["fields"]["amount_inr"] == 5000
    assert ex("1234567890", expecting="consumer_number", existing_category="electricity_bill_high")["fields"]["consumer_number"] == "1234567890"
    assert ex("Gupta Medical", expecting="merchant_name", existing_category="upi_failed_merchant")["fields"]["merchant_name"] == "Gupta Medical"


def test_correction_detected_and_merged():
    s = Session(id="s", language="en", mode="keyless", created_at="x", state="confirming", complaint_version=1)
    clarifier.apply_extraction(s, ex("20k ka UPI payment Sharma Kirana Store kal Sahyog Bank"))
    assert s.complaint.fields["amount_inr"] == 20000
    r = ex("nahin, amount 2000 tha", existing_category="upi_failed_merchant")
    assert r["correction"] and r["fields"]["amount_inr"] == 2000
    changed, _ = clarifier.apply_extraction(s, r)
    assert changed and s.complaint.fields["amount_inr"] == 2000


def test_readback_bilingual():
    s = Session(id="s", language="en", mode="keyless", created_at="x")
    clarifier.apply_extraction(s, ex("20k ka UPI payment Sharma Kirana Store kal Sahyog Bank"))
    assert "Sahyog Bank (Simulated)" in clarifier.readback(s.complaint, "en")
    assert "सिम्युलेटेड" in clarifier.readback(s.complaint, "hi")
