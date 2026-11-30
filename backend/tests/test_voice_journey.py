"""Phase 2: the flagship voice journey. One consent preview drives screen, speech, approval and the gateway."""
from app.safety.gateway import SafetyGateway
from app.util import spoken_reference
from app.workflow import consent as consent_mod
from tests.helpers import UPI_TEXT, approve, drive_to_confirming, wait_state
from tests.test_safety import mk_session

CORRECTION = "Nahi, bees hazaar nahi, do hazaar rupaye."
CORRECTION_HI = "नहीं, बीस हज़ार नहीं, दो हज़ार रुपये"


def preview(client, sid):
    r = client.get(f"/api/sessions/{sid}/consent-preview")
    assert r.status_code == 200, r.text
    return r.json()


def test_flagship_correction_20000_to_2000_keeps_facts_speaks_amount_and_invalidates_permission(client):
    sid, first = drive_to_confirming(client, UPI_TEXT, "hi")
    f0 = first["session"]["complaint"]["fields"]
    assert f0["amount_inr"] == 20000 and f0["upi_ref"] == "123456789012" and f0["txn_date"]
    pv_old = preview(client, sid)
    assert approve(client, sid).status_code == 200  # an earlier permission exists
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": CORRECTION, "input_mode": "browser_stt"}).json()
    s = r["session"]
    f1 = s["complaint"]["fields"]
    assert f1["amount_inr"] == 2000
    assert f1["txn_date"] == f0["txn_date"] and f1["upi_ref"] == f0["upi_ref"] and f1["merchant_name"] == f0["merchant_name"]
    assert "₹20,000" in r["prompt"]["text"] and "₹2,000" in r["prompt"]["text"]  # spoken: changed from -> to
    assert s["state"] == "confirming" and s["complaint_version"] == pv_old["complaint_version"] + 1
    assert s["consent"]["valid"] is False
    assert client.post(f"/api/sessions/{sid}/call", json={}).json()["error"] == "consent_required"
    # the earlier approval cannot be replayed: old version, or old preview on the new version
    assert client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv_old["complaint_version"]}).status_code == 409
    stale = client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": s["complaint_version"], "preview_digest": pv_old["digest"]})
    assert stale.status_code == 409 and stale.json()["error"] == "stale_preview"
    pv_new = preview(client, sid)
    assert pv_new["digest"] != pv_old["digest"]
    assert {f["key"]: f["display_hi"] for f in pv_new["fields"]}["amount_inr"] == "₹2,000"
    assert "₹2,000" in pv_new["spoken_hi"]


def test_devanagari_correction(client):
    sid, _ = drive_to_confirming(client, UPI_TEXT, "hi")
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": CORRECTION_HI}).json()
    assert r["session"]["complaint"]["fields"]["amount_inr"] == 2000


def test_single_preview_drives_consent_and_gateway(client):
    sid, _ = drive_to_confirming(client, UPI_TEXT + ". Mera mobile number 9876543210 hai", "en")
    pv = preview(client, sid)
    keys = [f["key"] for f in pv["fields"]]
    assert "phone_last4" in keys  # shown on screen AND approved: no hidden disclosure
    assert "description" not in keys
    assert [a["key"] for a in pv["permitted_actions"]] == consent_mod.PERMITTED_ACTIONS
    assert pv["institution"]["simulated"] is True and pv["complaint_version"] >= 1
    for f in pv["fields"]:
        assert consent_mod.spoken_label(f["label_en"]) in pv["spoken_en"] and consent_mod.spoken_label(f["label_hi"]) in pv["spoken_hi"]
    assert "(₹)" not in pv["spoken_hi"] and "(INR)" not in pv["spoken_en"]
    assert client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"],
                                                            "preview_digest": pv["digest"]}).status_code == 200
    s = client.get(f"/api/sessions/{sid}").json()
    assert sorted(s["consent"]["approved_fields"]) == sorted(keys) and s["consent"]["preview_digest"] == pv["digest"]


def test_description_and_unknown_fields_are_withheld_and_blocked():
    s = mk_session()
    s.complaint.fields["description"] = "long story"
    s.complaint.fields["aadhaar_guess"] = "1234"
    pv = consent_mod.preview(s)
    keys = [f["key"] for f in pv["fields"]]
    assert "description" not in keys and "aadhaar_guess" not in keys
    assert set(pv["withheld"]) >= {"description", "aadhaar_guess"}
    c = consent_mod.grant(s, pv)
    assert "aadhaar_guess" not in c.approved_fields
    s.consent = c
    s.state = "calling"
    from app.simulator.engine import InProcessTransport
    tr = InProcessTransport("bank_upi", "standard", 1)
    d = SafetyGateway().check_tool("say_to_helpline", {"message": "ref 1234", "disclosed_fields": ["aadhaar_guess"]}, s, tr)
    assert not d.allowed and d.code == "undisclosed_field"


def test_voice_approval_needs_preview_and_deliberate_phrase(client):
    sid, _ = drive_to_confirming(client, UPI_TEXT, "hi")
    pv = preview(client, sid)
    base = {"decision": "approve", "complaint_version": pv["complaint_version"], "via": "voice"}
    r = client.post(f"/api/sessions/{sid}/consent", json={**base, "utterance": "haan anumati deta hoon"})
    assert r.status_code == 422 and r.json()["error"] == "preview_required"
    for weak in ["haan", "haan theek hai", "call karo?", "nahi, call mat karo"]:
        r = client.post(f"/api/sessions/{sid}/consent", json={**base, "preview_digest": pv["digest"], "utterance": weak})
        assert r.status_code == 422 and r.json()["error"] == "not_deliberate", weak
    assert client.get(f"/api/sessions/{sid}").json()["consent"] is None
    r = client.post(f"/api/sessions/{sid}/consent", json={**base, "preview_digest": pv["digest"], "utterance": "हाँ, मैं अनुमति देता हूँ, कॉल कीजिए"})
    assert r.status_code == 200 and r.json()["consent"]["via"] == "voice"


def test_readback_yes_opens_preview_without_granting(client):
    sid, _ = drive_to_confirming(client, UPI_TEXT, "hi")
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": "haan sahi hai"}).json()
    assert r["voice_intent"] == "approve" and r["session"]["consent"] is None
    assert r["prompt"]["kind"] == "consent" and r["consent_preview"]["digest"] == preview(client, sid)["digest"]
    assert r["prompt"]["text"] == r["consent_preview"]["spoken_hi"]


def test_repeat_and_stop_intents_change_nothing(client):
    sid, first = drive_to_confirming(client, UPI_TEXT, "hi")
    v = first["session"]["complaint_version"]
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": "dobara boliye"}).json()
    assert r["voice_intent"] == "repeat" and r["prompt"]["text"] == first["prompt"]["text"]
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": "ruko"}).json()
    assert r["voice_intent"] == "stop"
    s = client.get(f"/api/sessions/{sid}").json()
    assert s["complaint_version"] == v and s["state"] == "confirming"


def test_reference_spoken_digit_by_digit_with_leading_zeros(client):
    assert spoken_reference("SIMBANK-UPI-2026-004512", "en").endswith("zero, zero, four, five, one, two")
    assert spoken_reference("SIMBANK-UPI-2026-004512", "hi").endswith("शून्य, शून्य, चार, पाँच, एक, दो")
    sid, _ = drive_to_confirming(client, UPI_TEXT, "hi")
    pv = preview(client, sid)
    client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
    client.post(f"/api/sessions/{sid}/call", json={"seed": 3})
    s = wait_state(client, sid, ["registered", "failed"], timeout=20)
    assert s["state"] == "registered"
    ref = s["last_prompt"]["text"].split("संदर्भ: ")[1].rstrip("।")
    assert spoken_reference(ref, "hi") in s["last_prompt"]["speak"]
