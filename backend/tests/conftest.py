import os

import pytest
from fastapi.testclient import TestClient

if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
    os.environ["SARTHI_LIVE_OAUTH"] = os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
for k in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ELEVENLABS_API_KEY"):
    os.environ.pop(k, None)
os.environ["SARTHI_STEP_DELAY_S"] = "0"

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line("markers", "live: opt-in tests that call real providers")


@pytest.fixture
def settings(tmp_path):
    return Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / "t.db")})


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c
