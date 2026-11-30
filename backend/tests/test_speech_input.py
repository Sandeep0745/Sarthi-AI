"""Phase 1: first microphone turn. Recording, recognition and playback are separate capabilities,
and every input route ends at the same complaint extractor."""
from datetime import date

import httpx
from fastapi.testclient import TestClient

from app.extraction.rules import extract
from app.main import create_app
from tests.helpers import new_session
from tests.test_providers import voice_env, wav_bytes

# The Phase 1 acceptance utterance, as a fixture. This proves only the downstream behaviour:
# a real human saying it into a real phone is a separate, manual check (docs/PHONE_CHECK.md).
SPOKEN_ROMAN = "Kal PhonePe se do hazaar rupaye kate, lekin college ko payment nahi mili"
# What Chrome's hi-IN recogniser typically emits for the same sentence (Devanagari, nukta, spaced brand)
SPOKEN_DEVANAGARI = [
    "कल फोनपे से दो हज़ार रुपये कटे लेकिन कॉलेज को पेमेंट नहीं मिली",
    "कल फ़ोन पे से ₹2000 कटे लेकिन कॉलेज को पेमेंट नहीं मिली",
    "कल फ़ोन पे से 2000 रुपये कटे लेकिन कॉलेज को पेमेंट नहीं मिली",  # decomposed nukta
]


def test_acceptance_utterance_extracts_in_both_scripts():
    for t in [SPOKEN_ROMAN, *SPOKEN_DEVANAGARI]:
        r = extract(t, today=date(2026, 11, 29))
        assert r["category"].startswith("upi"), t
        assert r["fields"]["amount_inr"] == 2000, t
        assert r["fields"]["txn_date"] == "2026-11-28", t
        assert r["fields"].get("upi_app") == "PhonePe", t


def test_browser_stt_transcript_reaches_extractor_and_is_labelled(client):
    sid = new_session(client, "hi")["id"]
    r = client.post(f"/api/sessions/{sid}/utterance", json={"text": SPOKEN_DEVANAGARI[0], "input_mode": "browser_stt"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["stt_provider"] == "browser"
    assert j["session"]["complaint"]["fields"]["amount_inr"] == 2000
    ev = client.get(f"/api/sessions/{sid}").json()
    assert ev["complaint"]["category"].startswith("upi")


def test_typed_is_default_and_unknown_mode_rejected(client):
    sid = new_session(client)["id"]
    assert client.post(f"/api/sessions/{sid}/utterance", json={"text": SPOKEN_ROMAN}).json()["stt_provider"] == "none"
    assert client.post(f"/api/sessions/{sid}/utterance", json={"text": "x", "input_mode": "telepathy"}).status_code == 422


def test_health_separates_recording_recognition_playback(client):
    h = client.get("/api/health").json()["speech"]
    assert h["server_stt"] is False and h["server_tts"] is False and h["browser_stt_accepted"] is True
    assert "audio/mp4" in h["accepted_audio"] and "audio/webm" in h["accepted_audio"]


def test_keyless_audio_is_actionable_503_and_bad_upload_still_415(client):
    sid = new_session(client)["id"]
    r = client.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.wav", wav_bytes(1), "audio/wav")})
    assert r.status_code == 503 and r.json()["provider"] == "server_stt_unavailable"
    r = client.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.pdf", b"x", "application/pdf")})
    assert r.status_code == 415
    # nothing about the case was lost
    assert client.get(f"/api/sessions/{sid}").json()["state"] == "intake"


def test_safari_mp4_recording_is_accepted_by_server_stt(tmp_path):
    seen = {}

    def ok(req):
        seen["body"] = req.content
        return httpx.Response(200, json={"text": SPOKEN_ROMAN, "words": [{"end": 4.0}]})

    st, svc = voice_env(tmp_path, ok)
    with TestClient(create_app(st, svc)) as c:
        for mime, name in [("audio/mp4", "u.m4a"), ("audio/mp4;codecs=mp4a.40.2", "u.m4a"), ("audio/x-m4a", "u.m4a"), ("audio/aac", "u.aac")]:
            sid = new_session(c, "hi")["id"]
            r = c.post(f"/api/sessions/{sid}/utterance", files={"audio": (name, b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 2000, mime)})
            assert r.status_code == 200, (mime, r.text)
            assert r.json()["stt_provider"] == "elevenlabs"
            assert r.json()["session"]["complaint"]["fields"]["amount_inr"] == 2000
        assert b"audio/mp4" in seen["body"] or b"audio/aac" in seen["body"]


def test_server_stt_silence_keeps_case(tmp_path):
    st, svc = voice_env(tmp_path, lambda r: httpx.Response(200, json={"text": "", "words": []}))
    with TestClient(create_app(st, svc)) as c:
        sid = new_session(c)["id"]
        c.post(f"/api/sessions/{sid}/utterance", json={"text": SPOKEN_ROMAN})
        before = c.get(f"/api/sessions/{sid}").json()
        r = c.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.webm", b"\x1aE\xdf\xa3" + b"\x00" * 2000, "audio/webm")})
        assert r.status_code == 422 and r.json()["error"] == "empty_transcript"
        after = c.get(f"/api/sessions/{sid}").json()
        assert after["complaint"] == before["complaint"] and after["complaint_version"] == before["complaint_version"]
