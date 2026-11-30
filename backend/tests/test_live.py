"""Opt-in live tests: `set -a; . ../.env; set +a; uv run pytest -m live -q -s` (spends a few cents of Claude)."""
import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.helpers import UPI_TEXT, ELEC_TEXT, approve, wait_state

pytestmark = pytest.mark.live


@pytest.fixture
def live(tmp_path, monkeypatch):
    # conftest strips provider keys at import; the live run needs them from the shell snapshot
    token = os.environ.get("SARTHI_LIVE_OAUTH") or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")
    if not (token or os.environ.get("ANTHROPIC_API_KEY")):
        pytest.skip("no Claude credentials in env")
    st = Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / "l.db"), **({"CLAUDE_CODE_OAUTH_TOKEN": token} if token else {}),
                            **({"ANTHROPIC_API_KEY": os.environ["ANTHROPIC_API_KEY"]} if os.environ.get("ANTHROPIC_API_KEY") else {})})
    with TestClient(create_app(st)) as c:
        yield c


@pytest.mark.parametrize("text,prefix", [(UPI_TEXT, "SIMBANK-UPI-"), (ELEC_TEXT, "SIMVIDYUT-BILL-")])
def test_live_ai_journey(live, text, prefix):
    sid = live.post("/api/sessions", json={"language": "en"}).json()["id"]
    r = live.post(f"/api/sessions/{sid}/utterance", json={"text": text}).json()
    assert r["extraction_provider"] == "claude", r
    assert approve(live, sid).status_code == 200
    assert live.post(f"/api/sessions/{sid}/call", json={"scenario_variant": "reordered"}).status_code == 202
    s = wait_state(live, sid, {"registered", "failed", "suspended_handoff"}, timeout=180)
    assert s["state"] == "registered", [e.text for e in live.app.state.svc.bus.history(sid)][-8:]
    assert live.get(f"/api/complaints/{s['complaint_id']}").json()["reference_id"].startswith(prefix)
