"""Phase 5: every case belongs to the browser profile (anonymous owner token) that created it."""
import asyncio
import sqlite3

import httpx
from fastapi.testclient import TestClient

from app.db import LEGACY_OWNER, Database
from app.main import create_app
from tests.helpers import UPI_TEXT, wait_state
from tests.test_providers import voice_env

A = {"x-sarthi-owner": "ownerA-0123456789abcdef"}
B = {"x-sarthi-owner": "ownerB-0123456789abcdef"}


def _file(c, h, text=UPI_TEXT):
    sid = c.post("/api/sessions", json={"language": "en"}, headers=h).json()["id"]
    r = c.post(f"/api/sessions/{sid}/utterance", json={"text": text}, headers=h).json()
    pv = c.get(f"/api/sessions/{sid}/consent-preview", headers=h).json()
    assert c.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"]}, headers=h).status_code == 200
    return sid, r


def _wait(c, sid, h, states=("registered",)):
    import time
    for _ in range(500):
        s = c.get(f"/api/sessions/{sid}", headers=h).json()
        if s["state"] in states:
            return s
        time.sleep(0.02)
    raise AssertionError(s["state"])


def test_two_profiles_same_fictional_transaction_are_isolated_and_same_owner_retry_dedupes(client):
    sa, _ = _file(client, A)
    sb, _ = _file(client, B)
    client.post(f"/api/sessions/{sa}/call", json={"seed": 7}, headers=A)
    client.post(f"/api/sessions/{sb}/call", json={"seed": 7}, headers=B)
    a, b = _wait(client, sa, A), _wait(client, sb, B)
    assert a["complaint_id"] != b["complaint_id"]  # B's identical transaction is NOT a duplicate of A's
    la = client.get("/api/complaints", headers=A).json()
    lb = client.get("/api/complaints", headers=B).json()
    assert [x["id"] for x in la] == [a["complaint_id"]] and [x["id"] for x in lb] == [b["complaint_id"]]
    # B cannot read or act on anything of A's: every route answers as if it did not exist
    for method, url in [("GET", f"/api/sessions/{sa}"), ("GET", f"/api/sessions/{sa}/events"), ("GET", f"/api/sessions/{sa}/consent-preview"),
                        ("POST", f"/api/sessions/{sa}/utterance"), ("POST", f"/api/sessions/{sa}/revoke"), ("POST", f"/api/sessions/{sa}/call"),
                        ("POST", f"/api/sessions/{sa}/language"), ("POST", f"/api/sessions/{sa}/consent"),
                        ("GET", f"/api/complaints/{a['complaint_id']}"), ("GET", f"/api/complaints/{a['complaint_id']}/receipt"),
                        ("GET", f"/api/complaints/{a['complaint_id']}/escalation"), ("POST", f"/api/complaints/{a['complaint_id']}/status-query")]:
        body = {"text": "x", "language": "en", "decision": "cancel", "complaint_version": 1}
        r = client.request(method, url, headers=B, json=body if method == "POST" else None)
        assert r.status_code == 404, (url, r.status_code)
    assert client.get(f"/api/complaints/{a['complaint_id']}/receipt?owner={A['x-sarthi-owner']}").status_code == 200  # link form
    # A files the same thing again: still deduplicated for A
    sa2, r2 = _file(client, A)
    assert "already have a similar complaint" in r2["prompt"]["text"]
    d = client.post(f"/api/sessions/{sa2}/call", json={}, headers=A).json()
    assert d["duplicate"] is True and d["complaint_id"] == a["complaint_id"]
    assert len(client.get("/api/complaints", headers=A).json()) == 1


def test_bad_owner_token_rejected(client):
    assert client.post("/api/sessions", json={"language": "en"}, headers={"x-sarthi-owner": "short"}).status_code == 400
    assert client.get("/api/complaints", headers={"x-sarthi-owner": "has spaces in it!!!!"}).status_code == 400


def test_existing_local_data_is_migrated_to_the_legacy_owner(tmp_path):
    p = tmp_path / "old.db"
    con = sqlite3.connect(p)
    con.executescript("""CREATE TABLE sessions(id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT);
        CREATE TABLE complaints(id TEXT PRIMARY KEY, session_id TEXT, category TEXT, institution_id TEXT, dedupe_key TEXT, status TEXT, created_at TEXT, data TEXT NOT NULL);
        INSERT INTO complaints VALUES('cmp_old','ses_old','upi_failed_merchant','sahyog_bank','k','registered','2026-11-28T00:00:00+00:00',
          '{"id":"cmp_old","session_id":"ses_old","status":"registered","category":"upi_failed_merchant","created_at":"2026-11-28T00:00:00+00:00","updated_at":"2026-11-28T00:00:00+00:00","history":[],"rules":[],"reference_id":"SIMBANK-UPI-2026-000001","fields":{},"institution":{"id":"sahyog_bank","name":"Sahyog Bank (Simulated)","simulated":true}}');""")
    con.commit(); con.close()
    db = Database(str(p))
    assert db.one("SELECT owner FROM complaints WHERE id='cmp_old'")["owner"] == LEGACY_OWNER
    from app.config import Settings
    with TestClient(create_app(Settings.load(env={"SARTHI_DB_PATH": str(p)}))) as c:
        assert c.get("/api/complaints", headers=A).json() == []
        assert [x["id"] for x in c.get("/api/complaints", headers={"x-sarthi-owner": LEGACY_OWNER}).json()] == ["cmp_old"]


def test_audio_is_served_only_to_its_owner(tmp_path):
    st, svc = voice_env(tmp_path, lambda r: httpx.Response(200, content=b"ID3fake"), budget=1000)
    with TestClient(create_app(st, svc)) as c:
        url = c.post("/api/tts", json={"text": "your amount is 2000", "role": "sarthi", "language": "en"}, headers=A).json()["audio_url"]
        assert c.get(url, headers=A).status_code == 200
        assert c.get(url, headers=B).status_code == 404
        assert c.get(url).status_code == 404
        assert c.get(f"{url}?owner={A['x-sarthi-owner']}").status_code == 200  # <audio src> form


def test_concurrent_tts_never_overspends_the_budget(tmp_path):
    calls = []

    async def slow(req):
        calls.append(req)
        await asyncio.sleep(0.05)
        return httpx.Response(200, content=b"ID3fake")
    st, svc = voice_env(tmp_path, slow, budget=25)

    async def go():
        res = await asyncio.gather(*[svc.voice.tts(f"text number {i:02d}", "sarthi", "en", owner="o" * 16) for i in range(6)],
                                   *[svc.voice.tts("same text again", "sarthi", "en", owner="o" * 16) for _ in range(3)], return_exceptions=True)
        return res
    res = asyncio.run(go())
    ok = [r for r in res if not isinstance(r, Exception)]
    assert svc.voice.chars_used() <= 25
    assert sum(1 for r in res if isinstance(r, Exception) and getattr(r, "status", None) == 429) >= 1
    assert len(calls) == svc.db.one("SELECT COUNT(*) AS n FROM budget_ledger WHERE kind='tts'")["n"]  # one ledger row per real generation
    assert ok


def test_failed_generation_releases_its_reservation(tmp_path):
    st, svc = voice_env(tmp_path, lambda r: httpx.Response(500, text="boom"), budget=100)
    try:
        asyncio.run(svc.voice.tts("hello there", "sarthi", "en"))
    except Exception:
        pass
    assert svc.voice.chars_used() == 0
