"""Phase 5: optional team test helpline (separate service, own menu, own ledger; HTTP text protocol, no audio)."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.service import Service
from testline.app import create_app as create_testline
from tests.helpers import UPI_TEXT, drive_to_confirming, wait_state


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("SARTHI_TRANSPORT", "testline")

    def make(menu="standard", drop=False):
        tl = TestClient(create_testline(str(tmp_path / f"tl-{menu}-{drop}.db"), menu=menu, drop_after_register=drop))
        st = Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / f"s-{menu}-{drop}.db"), "SARTHI_TRANSPORT": "testline"})
        svc = Service(st)
        svc.testline_client = tl
        return TestClient(create_app(st, svc)), tl, svc
    return make


def _call(c, variant="standard"):
    sid, r = drive_to_confirming(c, UPI_TEXT)
    pv = c.get(f"/api/sessions/{sid}/consent-preview").json()
    assert pv["institution"]["id"] == "team_testline" and "Test Helpline" in pv["institution"]["name"]  # consent names the real destination
    c.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
    run = c.post(f"/api/sessions/{sid}/call", json={"scenario_variant": variant, "seed": 7}).json()
    return sid, run["run_id"]


@pytest.mark.parametrize("menu", ["standard", "reordered"])
def test_same_independently_issued_reference_on_both_sides(env, menu):
    c, tl, svc = env(menu=menu)
    with c:
        sid, run_id = _call(c, menu)
        s = wait_state(c, sid, ["registered", "failed"], timeout=20)
        assert s["state"] == "registered"
        ref = c.get(f"/api/complaints/{s['complaint_id']}").json()["reference_id"]
        assert ref.startswith("TTL-UPI-")
        assert tl.get(f"/ledger/{ref}").json()["call_id"] == run_id       # the test line's own ledger, same reference
        assert tl.get("/ledger", params={"call_id": run_id}).json()["references"] == [ref]
        pressed = [e.data for e in svc.bus.history(sid) if e.type == "agent_action" and (e.data or {}).get("tool") == "press_digit"]
        assert pressed  # it navigated this line's own menu (digit 2 standard, 3 reordered)


def test_line_drops_after_registration_recovered_from_the_lines_ledger(env):
    c, tl, svc = env(drop=True)
    with c:
        sid, run_id = _call(c)
        s = wait_state(c, sid, ["registered", "failed"], timeout=20)
        assert s["state"] == "registered" and s["recovery"]["status"] == "recovered"
        refs = tl.get("/ledger", params={"call_id": run_id}).json()["references"]
        assert len(refs) == 1 and c.get(f"/api/complaints/{s['complaint_id']}").json()["reference_id"] == refs[0]
        assert any("line dropped" in (e.text or "") or "dropped" in (e.text or "") for e in svc.bus.history(sid))
        # a retry tap does not register a second time
        assert c.post(f"/api/sessions/{sid}/call", json={}).json().get("idempotent_replay") is True
        assert len(tl.get("/ledger", params={"call_id": run_id}).json()["references"]) == 1


def test_line_drops_and_ledger_unreadable_is_uncertain(env, monkeypatch):
    c, tl, svc = env(drop=True)

    def boom(self, call_id):
        raise RuntimeError("test line ledger unreachable")
    with c:
        monkeypatch.setattr(Service, "ledger_reference", boom)
        sid, _ = _call(c)
        s = wait_state(c, sid, ["registered", "failed"], timeout=20)
        assert s["state"] == "failed" and s["recovery"]["status"] == "uncertain"
        assert c.post(f"/api/sessions/{sid}/call", json={}).json()["error"] == "uncertain_registration"


def test_default_is_still_the_in_process_simulator(client):
    sid, _ = drive_to_confirming(client, UPI_TEXT)
    assert client.get(f"/api/sessions/{sid}/consent-preview").json()["institution"]["id"] == "sahyog_bank"


def test_testline_declares_no_audio():
    with TestClient(create_testline(":memory:")) as tl:
        assert tl.get("/info").json()["audio"] is False
