import json

import pytest

from app.extraction.rules import extract
from app.rules import engine as rules_engine
from app.safety.redact import redact
from tests.helpers import UPI_TEXT, approve, drive_to_confirming, full_journey, new_session, wait_state

import sqlite3


def events_of(settings, sid):
    con = sqlite3.connect(settings.db_path)
    return [json.loads(r[0]) for r in con.execute("select data from events where session_id=? order by seq", (sid,))]


DEV = lambda t: any("ऀ" <= ch <= "ॿ" for ch in t)


@pytest.mark.parametrize("text,secret", [
    ("मेरा ओटीपी 739104 है, कल 500 रुपये कटे", "739104"),
    ("मेरा ओ टी पी ७३९१०४ है", "७३९१०४"),
    ("739104 मेरा ओटीपी है", "739104"),
    ("mera otp 739104 hai", "739104"),
    ("मेरा पिन 4821", "4821"),
    ("पासवर्ड abc12345", "abc12345"),
    ("सीवीवी १२३", "१२३"),
    ("OTP 739104", "739104"),
])
def test_redact_devanagari_and_hinglish_credentials(text, secret):
    out = redact(text)
    assert secret not in out and "[redacted]" in out


def test_redact_keeps_non_credentials():
    assert "226001" in redact("पिनकोड 226001")
    assert "500" in redact("ओटीपी बताओ कल 500 रुपये")


def test_devanagari_otp_never_echoed_or_stored(client, settings):
    sid = client.post("/api/sessions", json={"language": "hi"}).json()["id"]
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": "मेरा ओटीपी 739104 है, कल 500 रुपये कटे"}).json()
    assert "739104" not in r["transcript"] and r["transcript_redacted"] is True
    assert "739104" not in json.dumps(r, ensure_ascii=False)
    assert "739104" not in json.dumps(events_of(settings, sid), ensure_ascii=False)
    assert "739104" not in json.dumps(client.get(f"/api/sessions/{sid}").json())
    import sqlite3
    con = sqlite3.connect(settings.db_path)
    dump = "".join(str(row) for t in ("sessions", "events") for row in con.execute(f"select * from {t}"))
    assert "739104" not in dump


@pytest.mark.parametrize("text,bank", [
    ("SBI account se 500 rupaye kate", "SBI"),
    ("mere HDFC khate se paise kate", "HDFC"),
    ("ICICI se paise kate", "ICICI"),
    ("Sahyog bank account se paise kate", "Sahyog"),
    ("मेरा एसबीआई खाता", "SBI"),
])
def test_bank_phrasings(text, bank):
    assert bank.lower() in extract(text, None, None, None)["fields"]["bank"].lower()


def test_rbi_ombudsman_has_hindi_explanation():
    r = next(x for x in rules_engine.evaluate("upi_failed_merchant", {"txn_date": "2026-11-20"}, "2026-11-28") if x["rule_id"] == "rbi_integrated_ombudsman")
    hi = r["explanation_hi"]
    assert "30" in hi and "90" in hi and "14448" in hi and "cms.rbi.org.in" in hi and "लोकपाल" in hi


def test_hindi_journey_has_hindi_events_and_complaint(client, settings):
    sid, _ = full_journey(client, UPI_TEXT, lang="hi")
    s = wait_state(client, sid, {"registered"})
    evs = events_of(settings, sid)
    for e in evs:
        if e["type"] in ("outcome", "reference", "handoff") or (e["type"] == "state" and e["actor"] == "system"):
            assert e["text_hi"] and DEV(e["text_hi"]), e
    c = client.get(f"/api/complaints/{s['complaint_id']}").json()
    assert all(DEV(h["detail_hi"]) for h in c["history"]) and all(h["detail"] for h in c["history"])
    assert all(DEV(x) and "escalation" not in x.lower() for x in c["next_steps_hi"])
    sq = client.post(f"/api/complaints/{c['id']}/status-query", json={"text": "स्थिति बताओ"}).json()["spoken_text"]
    assert "स्थिति: दर्ज" in sq and "registered" not in sq


def test_hindi_handoff_and_resume_events(client, settings):
    sid, _ = full_journey(client, UPI_TEXT, variant="chaos", lang="hi")
    wait_state(client, sid, {"suspended_handoff"})
    client.post(f"/api/sessions/{sid}/handoff/resolve", json={"action": "resume"})
    wait_state(client, sid, {"registered", "failed", "suspended_handoff", "calling"})
    evs = events_of(settings, sid)
    for e in evs:
        if e["type"] in ("handoff", "safety") or "Resuming" in e["text"]:
            assert e["text_hi"] and DEV(e["text_hi"]), e


def test_duplicate_call_reaches_terminal_state_and_links(client, settings):
    sid, first = full_journey(client, UPI_TEXT)
    wait_state(client, sid, {"registered"})
    sid2, _ = drive_to_confirming(client, UPI_TEXT, "hi")
    approve(client, sid2)
    dup = client.post(f"/api/sessions/{sid2}/call", json={}).json()
    assert dup["duplicate"] is True
    s2 = client.get(f"/api/sessions/{sid2}").json()
    assert s2["state"] == "registered" and s2["complaint_id"] == dup["complaint_id"]
    evs = events_of(settings, sid2)
    dups = [e for e in evs if e["type"] == "outcome" and e["data"].get("outcome") == "duplicate"]
    assert dups and DEV(dups[0]["text_hi"])
    assert "event: done" in client.get(f"/api/sessions/{sid2}/events").text
    again = client.post(f"/api/sessions/{sid2}/call", json={})
    assert again.status_code == 200 and again.json()["duplicate"] is True
