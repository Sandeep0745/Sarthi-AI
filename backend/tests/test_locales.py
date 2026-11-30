"""Phase 4: Punjabi first, then 10 regional languages. Written-text fixtures only: these do not show that a fluent
speaker can complete the journey by voice (docs/LANGUAGES.md keeps that as 'awaiting fluent review')."""
from datetime import date

import pytest

from app.extraction.rules import extract
from app.i18n import LOCALES, to_devanagari
from app.i18n.matrix import EXTRACTION_FIXTURES, capability_matrix
from app.i18n.messages import CORE, MSG, t
from app.util import spoken_reference
from tests.helpers import wait_state

TODAY = date(2026, 11, 29)
PA_INTAKE = "ਕੱਲ੍ਹ PhonePe ਤੋਂ ਸ਼ਰਮਾ ਕਿਰਿਆਨਾ ਸਟੋਰ ਨੂੰ ਵੀਹ ਹਜ਼ਾਰ ਰੁਪਏ ਭੇਜੇ, ਪੈਸੇ ਕੱਟੇ ਪਰ ਦੁਕਾਨ ਨੂੰ ਪੇਮੈਂਟ ਨਹੀਂ ਮਿਲੀ। UPI ref 512345678901"
PA_CORRECTION = "ਵੀਹ ਹਜ਼ਾਰ ਨਹੀਂ, ਦੋ ਹਜ਼ਾਰ ਰੁਪਏ"

UPI = {
    "pa": "ਕੱਲ੍ਹ PhonePe ਤੋਂ ਦੋ ਹਜ਼ਾਰ ਰੁਪਏ ਕੱਟੇ ਪਰ ਦੁਕਾਨ ਨੂੰ ਪੇਮੈਂਟ ਨਹੀਂ ਮਿਲੀ",
    "mr": "काल PhonePe वरून दोन हजार रुपये कापले पण दुकानाला पेमेंट मिळाले नाही",
    "bn": "গতকাল PhonePe থেকে দুই হাজার টাকা কেটে গেছে কিন্তু দোকান পেমেন্ট পায়নি",
    "gu": "ગઈકાલે PhonePe થી બે હજાર રૂપિયા કપાયા પણ દુકાનને પેમેન્ટ મળ્યું નથી",
    "ta": "நேற்று PhonePe மூலம் இரண்டாயிரம் ரூபாய் கழிக்கப்பட்டது ஆனால் கடைக்கு பேமெண்ட் வரவில்லை",
    "te": "నిన్న PhonePe ద్వారా రెండు వేల రూపాయలు కట్ అయ్యాయి కానీ షాప్‌కి పేమెంట్ రాలేదు",
    "kn": "ನಿನ್ನೆ PhonePe ಮೂಲಕ ಎರಡು ಸಾವಿರ ರೂಪಾಯಿ ಕಟ್ ಆಯಿತು ಆದರೆ ಅಂಗಡಿಗೆ ಪೇಮೆಂಟ್ ಬರಲಿಲ್ಲ",
    "ml": "ഇന്നലെ PhonePe വഴി രണ്ടായിരം രൂപ പോയി പക്ഷേ കടയ്ക്ക് പേയ്മെന്റ് കിട്ടിയില്ല",
    "or": "ଗତକାଲି PhonePe ରୁ ଦୁଇ ହଜାର ଟଙ୍କା କଟିଗଲା କିନ୍ତୁ ଦୋକାନକୁ ପେମେଣ୍ଟ ମିଳିଲା ନାହିଁ",
    "as": "কালি PhonePe ৰ জৰিয়তে দুই হাজাৰ টকা কাটিলে কিন্তু দোকানে পেমেণ্ট নাপালে",
    "hi": "कल PhonePe से दो हज़ार रुपये कटे लेकिन दुकान को पेमेंट नहीं मिली",
    "en": "Yesterday two thousand rupees were debited via PhonePe but the shop did not get the payment",
}
ELEC = {  # bill amount 9800 written in each script's own digits where natural, consumer number 4471203398
    "pa": "ਮੇਰਾ ਬਿਜਲੀ ਦਾ ਬਿੱਲ ੯੮੦੦ ਰੁਪਏ ਆਇਆ ਹੈ, ਖਪਤਕਾਰ ਨੰਬਰ 4471203398",
    "mr": "माझे वीज बिल ९८०० रुपये आले आहे, ग्राहक क्रमांक consumer 4471203398",
    "bn": "আমার বিদ্যুৎ বিল ৯৮০০ টাকা এসেছে, কনজিউমার নম্বর consumer 4471203398",
    "gu": "મારું વીજળી બિલ ૯૮૦૦ રૂપિયા આવ્યું છે, ગ્રાહક નંબર consumer 4471203398",
    "ta": "என் மின்சாரம் பில் 9800 ரூபாய் வந்தது, consumer number 4471203398",
    "te": "నా కరెంట్ బిల్లు 9800 రూపాయలు వచ్చింది, consumer number 4471203398",
    "kn": "ನನ್ನ ವಿದ್ಯುತ್ ಬಿಲ್ ೯೮೦೦ ರೂಪಾಯಿ ಬಂದಿದೆ, consumer number 4471203398",
    "ml": "എന്റെ വൈദ്യുതി ബിൽ 9800 രൂപ വന്നു, consumer number 4471203398",
    "or": "ମୋର ବିଦ୍ୟୁତ ବିଲ ୯୮୦୦ ଟଙ୍କା ଆସିଛି, consumer number 4471203398",
    "as": "মোৰ বিদ্যুৎ বিল ৯৮০০ টকা আহিছে, consumer number 4471203398",
    "hi": "मेरा बिजली का बिल 9800 रुपये आया है, उपभोक्ता नंबर 4471203398",
    "en": "My electricity bill came to 9800 rupees, consumer number 4471203398",
}


@pytest.mark.parametrize("lang", list(UPI))
def test_upi_fixture(lang):
    r = extract(UPI[lang], today=TODAY)
    assert r["category"].startswith("upi"), lang
    assert r["fields"]["amount_inr"] == 2000 and r["fields"]["txn_date"] == "2026-11-28" and r["fields"]["upi_app"] == "PhonePe", (lang, r)


@pytest.mark.parametrize("lang", list(ELEC))
def test_electricity_fixture(lang):
    r = extract(ELEC[lang], today=TODAY)
    assert r["category"] == "electricity_bill_high", lang
    assert r["fields"]["billed_amount_inr"] == 9800 and r["fields"]["consumer_number"] == "4471203398", (lang, r)


def test_matrix_claims_are_backed_by_fixtures():
    for row in capability_matrix()["rows"]:
        if row["extraction"] == "text_tested":
            assert row["workflow"] in EXTRACTION_FIXTURES[row["language"]]
            assert row["language"] in (UPI if row["workflow"] == "upi" else ELEC)
        assert row["spoken_journey"] != "verified"  # nothing is speaker-verified until a human check is recorded
    assert len({r["language"] for r in capability_matrix()["rows"]}) == 12


def test_catalog_complete_and_formats():
    for lang in MSG:
        missing = [k for k in CORE if k not in MSG[lang]]
        assert not missing, (lang, missing)
        assert "{summary}" in MSG[lang]["readback"] and "{inst}" in MSG[lang]["readback"]
        assert len(MSG[lang]["digits"].split()) == 10


def test_normaliser_digits_and_parallel_scripts():
    assert to_devanagari("੯੮੦੦ ৯৮০০ ૯૮૦૦ ୯୮୦୦ ௯௮௦௦ ౯౮౦౦ ೯೮೦೦ ൯൮൦൦") == " ".join(["9800"] * 8)
    assert to_devanagari("ਹਜ਼ਾਰ") == "हज़ार"


def _pa_to_readback(client):
    sid = client.post("/api/sessions", json={"language": "pa"}).json()["id"]
    first = client.post(f"/api/sessions/{sid}/utterance", json={"text": PA_INTAKE}).json()
    assert first["prompt"]["text"] == t("q.bank", "pa")  # clarification in Punjabi
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": "Sahyog Bank"}).json()
    assert r["session"]["state"] == "confirming"
    assert r["prompt"]["text"].startswith("ਮੈਂ ਇਹ ਸਮਝਿਆ:") and "₹20,000" in r["prompt"]["text"]
    return sid, r


def test_punjabi_flagship_correction_keeps_facts(client):
    sid, r0 = _pa_to_readback(client)
    f0 = r0["session"]["complaint"]["fields"]
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": PA_CORRECTION, "input_mode": "browser_stt"}).json()
    f1 = r["session"]["complaint"]["fields"]
    assert f1["amount_inr"] == 2000 and f1["txn_date"] == f0["txn_date"] and f1["upi_ref"] == f0["upi_ref"] == "512345678901"
    assert "ਰਕਮ ₹20,000 ਤੋਂ ਬਦਲ ਕੇ ₹2,000 ਕੀਤੀ।" in r["prompt"]["text"]
    pv = client.get(f"/api/sessions/{sid}/consent-preview").json()
    assert pv["language"] == "pa" and pv["spoken"].startswith("ਮੈਂ Sahyog Bank ਦੀ ਸਿਮੂਲੇਟਿਡ")
    assert {f["key"]: f["label"] for f in pv["fields"]}["amount_inr"] == "ਰਕਮ"
    assert pv["permitted_actions"][0]["label"] == "ਹੈਲਪਲਾਈਨ ਦਾ ਮੀਨੂ ਚਲਾਉਣਾ"


def test_switch_punjabi_to_hindi_mid_case_preserves_the_complaint(client):
    sid, _ = _pa_to_readback(client)
    client.post(f"/api/sessions/{sid}/utterance", json={"text": PA_CORRECTION})
    before = client.get(f"/api/sessions/{sid}").json()
    r = client.post(f"/api/sessions/{sid}/language", json={"language": "hi"}).json()
    after = r["session"]
    assert after["id"] == before["id"] and after["language"] == "hi"
    assert after["complaint"] == before["complaint"] and after["complaint_version"] == before["complaint_version"]
    f = after["complaint"]["fields"]
    assert f["amount_inr"] == 2000 and f["txn_date"] == before["complaint"]["fields"]["txn_date"] and f["upi_ref"] == "512345678901"
    assert r["prompt"]["text"].startswith("मैंने यह समझा:") and r["prompt"]["language"] == "hi"
    assert client.post(f"/api/sessions/{sid}/language", json={"language": "xx"}).status_code == 422


def test_english_representative_asks_fee_citizen_warned_in_punjabi(client):
    sid, _ = _pa_to_readback(client)
    pv = client.get(f"/api/sessions/{sid}/consent-preview").json()
    client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
    client.post(f"/api/sessions/{sid}/call", json={"scenario_variant": "scam", "seed": 7})
    wait_state(client, sid, ["suspended_handoff"], timeout=20)
    evs = client.app.state.svc.bus.history(sid)
    rep = [e for e in evs if e.type == "ivr" and e.actor == "rep"]
    assert rep and all(e.text for e in rep)  # the simulated representative speaks English
    stop = [e for e in evs if e.type == "handoff"][-1]
    assert stop.data["language"] == "pa"
    local = stop.data["text_local"]
    assert local.startswith("ਸਾਰਥੀ ਸ਼ੀਲਡ ਨੇ ਕਾਲ ਰੋਕ ਦਿੱਤੀ।") and t(f"shield.cat.{stop.data['category']}", "pa") in local


def test_punjabi_outcome_reads_reference_in_punjabi_digits(client):
    sid, _ = _pa_to_readback(client)
    pv = client.get(f"/api/sessions/{sid}/consent-preview").json()
    client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
    client.post(f"/api/sessions/{sid}/call", json={"seed": 3})
    s = wait_state(client, sid, ["registered"], timeout=20)
    ref = s["last_prompt"]["text"].split("ਹਵਾਲਾ: ")[1].rstrip("।")
    assert spoken_reference(ref, "pa") in s["last_prompt"]["speak"] and "ਸਿਫ਼ਰ" in spoken_reference("SIMBANK-UPI-2026-004512", "pa")


def test_voice_cache_identity_includes_locale(client):
    v = client.app.state.svc.voice
    assert v.cache_key("ਦੋ", "voice1", "pa") != v.cache_key("ਦੋ", "voice1", "hi")


def test_legacy_sessions_unchanged(client):
    for lang, greet in (("hi", "नमस्ते, मैं सारथी हूँ।"), ("en", "Hello, I am Sarthi.")):
        s = client.post("/api/sessions", json={"language": lang}).json()
        assert s["last_prompt"]["text"].startswith(greet)
    assert client.get("/api/locales").json()["locales"][2]["code"] == "pa"
    assert set(LOCALES) == {"en", "hi", "pa", "mr", "bn", "gu", "ta", "te", "kn", "ml", "or", "as"}
