"""Environment-driven settings. Secrets are read from env only and never logged."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_db_path() -> str:
    explicit = os.environ.get("SARTHI_DB_PATH")
    if explicit:
        return explicit
    p = Path("/data")
    if p.is_dir() and os.access(p, os.W_OK):
        return "/data/sarthi.db"
    return str(Path("./data/sarthi.db").resolve())


@dataclass
class Settings:
    db_path: str = ""
    audio_dir: str = ""
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:3000"])
    model: str = "claude-haiku-5-5"
    anthropic_api_key: str | None = None
    oauth_token: str | None = None
    elevenlabs_key: str | None = None
    el_budget: int = 6000
    el_stt_model: str = "scribe_v2"
    el_tts_model: str = "eleven_flash_v2_5"
    voices: dict[str, str] = field(default_factory=dict)
    max_steps: int = 40
    call_timeout_s: float = 120.0
    max_clarifications: int = 6
    max_agent_turns: int = 40
    rate_limit_per_min: int = 60
    session_cost_cap_usd: float = 0.50
    default_seed: int = 7
    transport: str = "simulator"  # simulator (default) | testline (optional team test helpline, UPI only)
    testline_url: str = "http://localhost:8090"

    @property
    def claude_auth(self) -> str | None:
        if self.anthropic_api_key:
            return "api_key"
        if self.oauth_token:
            return "oauth_token"
        return None

    @property
    def claude_live(self) -> bool:
        return self.claude_auth is not None

    @property
    def voice_live(self) -> bool:
        return bool(self.elevenlabs_key)

    @property
    def default_mode(self) -> str:
        if self.claude_live and self.voice_live:
            return "full_voice"
        return "live_ai" if self.claude_live else "keyless"

    @classmethod
    def load(cls, env: dict[str, str] | None = None, **over) -> "Settings":
        e = dict(os.environ if env is None else env)
        db = e.get("SARTHI_DB_PATH") or _default_db_path()
        s = cls(
            db_path=db,
            transport=e.get("SARTHI_TRANSPORT", "simulator"),
            testline_url=e.get("SARTHI_TESTLINE_URL", "http://localhost:8090"),
            audio_dir=e.get("SARTHI_AUDIO_DIR") or str(Path(db).parent / "audio"),
            cors_origins=[o.strip() for o in e.get("SARTHI_CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
            model=e.get("SARTHI_MODEL", "claude-haiku-5-5"),
            anthropic_api_key=e.get("ANTHROPIC_API_KEY") or None,
            oauth_token=e.get("CLAUDE_CODE_OAUTH_TOKEN") or None,
            elevenlabs_key=e.get("ELEVENLABS_API_KEY") or None,
            el_budget=int(e.get("ELEVENLABS_CHAR_BUDGET", "6000")),
            el_stt_model=e.get("ELEVENLABS_STT_MODEL", "scribe_v2"),
            el_tts_model=e.get("ELEVENLABS_TTS_MODEL", "eleven_flash_v2_5"),
            voices={
                "sarthi": e.get("ELEVENLABS_VOICE_SARTHI", "EXAVITQu4vr4xnSDxMaL"),  # Sarah
                "ivr": e.get("ELEVENLABS_VOICE_IVR", "XrExE9yKIg1WjnnlVkGX"),  # Matilda
                "rep": e.get("ELEVENLABS_VOICE_REP", "onwK4e9ZLuTAKqWW03F9"),  # Daniel
            },
            max_steps=int(e.get("SARTHI_MAX_STEPS", "40")),
            call_timeout_s=float(e.get("SARTHI_CALL_TIMEOUT_S", "120")),
            rate_limit_per_min=int(e.get("SARTHI_RATE_LIMIT_PER_MIN", "60")),
        )
        for k, v in over.items():
            setattr(s, k, v)
        return s

    def claude_env(self) -> dict[str, str]:
        """Env passed to the Claude Code CLI (never logged)."""
        out = {}
        if self.anthropic_api_key:
            out["ANTHROPIC_API_KEY"] = self.anthropic_api_key
        if self.oauth_token:
            out["CLAUDE_CODE_OAUTH_TOKEN"] = self.oauth_token
        return out
