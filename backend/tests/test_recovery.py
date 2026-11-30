"""Phase 3: recovery. A restart, refresh, reconnect or double tap never creates a second complaint or a stuck case;
outcomes after an interruption come from the helpline's own reference ledger, never from a guess."""
import asyncio
import json

import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import Service
from app.util import now_iso
from tests.helpers import UPI_TEXT, approve, drive_to_confirming, wait_state


def _interrupted_call(settings, ledger_ref: str | None):
    """Leave the DB exactly as a crash mid-call would: session 'calling', run 'running', no task."""
    svc = Service(settings)
    with TestClient(create_app(settings, svc)) as c:
        sid, _ = drive_to_confirming(c, UPI_TEXT)
        approve(c, sid)
    s = svc.get_session(sid)
    s.state = "calling"
    svc.save(s)
    svc.db.execute("INSERT INTO runs(id,session_id,idem_key,status,variant,seed,navigator,started_at) VALUES(?,?,?,?,?,?,?,?)",
                   ("run_crash", sid, f"{sid}:{s.complaint_version}", "running", "standard", 7, "heuristic", now_iso()))
    if ledger_ref:
        svc.db.execute("INSERT INTO sim_ledger VALUES(?,?,?,?)", (ledger_ref, "run_crash", "bank_upi", now_iso()))
    return sid


def test_restart_after_reference_issued_registers_from_ledger_without_second_call(settings):
    sid = _interrupted_call(settings, "SIMBANK-UPI-2026-004512")
    with TestClient(create_app(settings)) as c:  # "restart": a fresh service on the same database
        s = c.get(f"/api/sessions/{sid}").json()
        assert s["state"] == "registered" and s["recovery"]["status"] == "recovered"
        cmp = c.get(f"/api/complaints/{s['complaint_id']}").json()
        assert cmp["reference_id"] == "SIMBANK-UPI-2026-004512"   # leading zeros intact
        r = c.post(f"/api/sessions/{sid}/call", json={})          # a retry tap after the restart
        assert r.json().get("idempotent_replay") is True and r.json()["run_id"] == "run_crash"  # replay, not a new call
        runs = c.app.state.svc.db.all("SELECT status FROM runs WHERE session_id=?", (sid,))
        assert [x["status"] for x in runs] == ["completed"]
        assert len(c.get("/api/complaints").json()) == 1


def test_restart_before_reference_fails_truthfully_and_retry_is_safe(settings):
    sid = _interrupted_call(settings, None)
    with TestClient(create_app(settings)) as c:
        s = c.get(f"/api/sessions/{sid}").json()
        assert s["state"] == "failed" and s["recovery"]["status"] == "not_registered"
        assert "Nothing was registered" in s["last_prompt"]["text"]
        r = c.post(f"/api/sessions/{sid}/call", json={"seed": 7})
        assert r.status_code in (200, 202) and r.json()["run_id"]
        s = wait_state(c, sid, ["registered", "failed"], timeout=20)
        assert s["state"] == "registered"
        assert len(c.get("/api/complaints").json()) == 1


def test_unreadable_ledger_is_uncertain_and_blocks_blind_retry(settings, monkeypatch):
    sid = _interrupted_call(settings, None)

    def boom(self, call_id):
        raise RuntimeError("helpline record unreachable")
    monkeypatch.setattr(Service, "ledger_reference", boom)
    with TestClient(create_app(settings)) as c:
        s = c.get(f"/api/sessions/{sid}").json()
        assert s["state"] == "failed" and s["recovery"]["status"] == "uncertain"
        r = c.post(f"/api/sessions/{sid}/call", json={})
        assert r.status_code == 409 and r.json()["error"] == "uncertain_registration"
    monkeypatch.undo()  # the record is reachable again and shows nothing: now a retry may call
    with TestClient(create_app(settings)) as c:
        r = c.post(f"/api/sessions/{sid}/call", json={"seed": 7})
        assert r.status_code in (200, 202) and r.json()["run_id"]
        assert wait_state(c, sid, ["registered", "failed"], timeout=20)["state"] == "registered"


def test_retry_after_failed_call_reuses_a_reference_the_helpline_already_issued(settings):
    svc = Service(settings)
    with TestClient(create_app(settings, svc)) as c:
        sid, _ = drive_to_confirming(c, UPI_TEXT)
        approve(c, sid)
        s = svc.get_session(sid)
        s.state = "failed"
        svc.save(s)
        svc.db.execute("INSERT INTO runs(id,session_id,idem_key,status,variant,seed,navigator,started_at) VALUES(?,?,?,?,?,?,?,?)",
                       ("run_lost", sid, f"{sid}:{s.complaint_version}", "failed", "standard", 7, "heuristic", now_iso()))
        svc.db.execute("INSERT INTO sim_ledger VALUES(?,?,?,?)", ("SIMBANK-UPI-2026-000777", "run_lost", "bank_upi", now_iso()))
        r = c.post(f"/api/sessions/{sid}/call", json={}).json()
        assert r["recovered"] is True and r["run_id"] is None
        assert c.get(f"/api/complaints/{r['complaint_id']}").json()["reference_id"] == "SIMBANK-UPI-2026-000777"


def test_concurrent_double_submission_places_one_call(settings):
    app = create_app(settings)

    async def go():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                sid = (await c.post("/api/sessions", json={"language": "en"})).json()["id"]
                await c.post(f"/api/sessions/{sid}/utterance", json={"text": UPI_TEXT})
                v = (await c.get(f"/api/sessions/{sid}")).json()["complaint_version"]
                await c.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": v})
                rs = await asyncio.gather(*[c.post(f"/api/sessions/{sid}/call", json={"seed": 7}) for _ in range(5)])
                ids = {r.json().get("run_id") for r in rs if r.status_code in (200, 202)}
                for _ in range(400):
                    if (await c.get(f"/api/sessions/{sid}")).json()["state"] in ("registered", "failed"):
                        break
                    await asyncio.sleep(0.02)
                return ids, (await c.get("/api/complaints")).json()
    ids, complaints = asyncio.run(go())
    assert len(ids) == 1 and len(complaints) == 1


def test_refresh_and_stream_reconnect_replay_the_same_events(client):
    sid, _ = drive_to_confirming(client, UPI_TEXT)
    approve(client, sid)
    client.post(f"/api/sessions/{sid}/call", json={"seed": 7})
    wait_state(client, sid, ["registered"], timeout=20)

    def seqs():
        out = []
        with client.stream("GET", f"/api/sessions/{sid}/events") as r:
            for line in r.iter_lines():
                if line.startswith("data:") and '"seq"' in line:
                    out.append(json.loads(line[5:])["seq"])
        return out
    a, b = seqs(), seqs()
    assert a and a == b and a == sorted(set(a))  # a reconnect replays identical, ordered, unique events
