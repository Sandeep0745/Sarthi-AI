"""ElevenLabs STT/TTS with disk cache and a hard character budget. Never generates audio at startup."""
from __future__ import annotations

import asyncio
import hashlib
import io
import re
import wave
from pathlib import Path

import httpx

from app.config import Settings
from app.db import Database
from app.models import ProviderError
from app.util import now_iso

API = "https://api.elevenlabs.io/v1"
ATTRIBUTION = "Voice by ElevenLabs"
# Every container a browser MediaRecorder can produce: Chrome/Firefox -> webm/ogg, Safari/iOS -> mp4 (AAC).
# ElevenLabs Scribe accepts all of these.
ALLOWED_MIME = {"audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/wave", "audio/mpeg", "audio/mp3",
                "audio/mp4", "audio/x-m4a", "audio/m4a", "audio/aac", "video/webm", "video/mp4"}
MAX_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 60
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class VoiceService:
    def __init__(self, settings: Settings, db: Database, transport: httpx.AsyncBaseTransport | None = None):
        self.s, self.db = settings, db
        self.client = httpx.AsyncClient(timeout=30.0, transport=transport)
        self._inflight: dict[str, asyncio.Lock] = {}
        Path(settings.audio_dir).mkdir(parents=True, exist_ok=True) if settings.voice_live else None

    @property
    def live(self) -> bool:
        return self.s.voice_live

    def chars_used(self) -> int:
        r = self.db.one("SELECT COALESCE(SUM(chars),0) AS n FROM budget_ledger WHERE kind='tts'")
        return int(r["n"])

    def cache_key(self, text: str, voice: str, language: str = "") -> str:
        # language is part of the identity: the same characters can be read differently per locale
        return hashlib.sha256(f"{text}|{voice}|{self.s.el_tts_model}|{language}".encode()).hexdigest()

    def cached_path(self, h: str) -> Path | None:
        if not HASH_RE.match(h):
            return None
        p = Path(self.s.audio_dir) / f"{h}.mp3"
        return p if p.exists() else None

    def owned(self, h: str, owner: str) -> bool:
        return self.db.one("SELECT 1 FROM audio_owner WHERE hash=? AND owner=?", (h, owner)) is not None

    def _own(self, h: str, owner: str | None) -> None:
        if owner:
            self.db.execute("INSERT OR IGNORE INTO audio_owner(hash, owner) VALUES(?,?)", (h, owner))

    async def tts(self, text: str, role: str, language: str, owner: str | None = None) -> tuple[str | None, str]:
        """Returns (audio_url, provider). provider none => frontend should use browser speechSynthesis."""
        if not self.live:
            return None, "none"
        text = text.strip()[:600]
        if not text:
            return None, "none"
        voice = self.s.voices.get(role)
        if not voice:
            raise ProviderError("elevenlabs", f"unknown role {role}", 400)
        h = self.cache_key(text, voice, language)
        lock = self._inflight.setdefault(h, asyncio.Lock())
        async with lock:  # identical concurrent requests generate once
            if self.cached_path(h):
                self._own(h, owner)
                return f"/api/audio/{h}.mp3", "cache"
            # Reserve the characters atomically BEFORE calling the provider: concurrent requests cannot both pass the check.
            cur = self.db.execute("INSERT INTO budget_ledger(ts,kind,chars,ref) SELECT ?, 'tts', ?, ? "
                                  "WHERE (SELECT COALESCE(SUM(chars),0) FROM budget_ledger WHERE kind='tts') + ? <= ?",
                                  (now_iso(), len(text), "reserved:" + h[:12], len(text), self.s.el_budget))
            if cur.rowcount != 1:
                used = self.chars_used()
                raise ProviderError("elevenlabs", f"ElevenLabs character budget exhausted ({used}/{self.s.el_budget}); refusing to generate", 429)
            rid = cur.lastrowid
            try:
                try:
                    r = await self.client.post(f"{API}/text-to-speech/{voice}", params={"output_format": "mp3_22050_32"},
                                               headers={"xi-api-key": self.s.elevenlabs_key, "accept": "audio/mpeg"},
                                               json={"text": text, "model_id": self.s.el_tts_model})
                except httpx.HTTPError as e:
                    raise ProviderError("elevenlabs", f"TTS network error: {type(e).__name__}") from e
                if r.status_code != 200:
                    raise ProviderError("elevenlabs", f"TTS failed with HTTP {r.status_code}: {_err(r)}")
            except BaseException:
                self.db.execute("DELETE FROM budget_ledger WHERE id=?", (rid,))  # nothing was generated: release the reservation
                raise
            Path(self.s.audio_dir).mkdir(parents=True, exist_ok=True)
            (Path(self.s.audio_dir) / f"{h}.mp3").write_bytes(r.content)
            self.db.execute("UPDATE budget_ledger SET ref=? WHERE id=?", (h[:12], rid))
            self._own(h, owner)
            return f"/api/audio/{h}.mp3", "elevenlabs"

    @staticmethod
    def validate_upload(data: bytes, mime: str) -> None:
        base = (mime or "").split(";")[0].strip().lower()
        if base not in ALLOWED_MIME:
            raise ProviderError("upload", f"unsupported audio type '{base}'", 415)
        if len(data) > MAX_BYTES:
            raise ProviderError("upload", "audio larger than 2 MB", 413)
        if not data:
            raise ProviderError("upload", "empty audio", 400)
        if base in ("audio/wav", "audio/x-wav", "audio/wave"):
            try:
                with wave.open(io.BytesIO(data)) as w:
                    if w.getnframes() / float(w.getframerate()) > MAX_SECONDS:
                        raise ProviderError("upload", "audio longer than 60 s", 413)
            except wave.Error as e:
                raise ProviderError("upload", "invalid wav file", 400) from e

    async def stt(self, data: bytes, mime: str) -> str:
        self.validate_upload(data, mime)  # validate first so a bad upload is a 4xx even in keyless mode
        if not self.live:
            raise ProviderError("server_stt_unavailable", "server speech-to-text needs ELEVENLABS_API_KEY; use browser speech recognition or type", 503)
        base = mime.split(";")[0].strip().lower()
        try:  # audio is sent from memory; nothing is written to disk
            r = await self.client.post(f"{API}/speech-to-text", headers={"xi-api-key": self.s.elevenlabs_key},
                                       data={"model_id": self.s.el_stt_model, "tag_audio_events": "false"},
                                       files={"file": ("utterance", data, base)})
        except httpx.HTTPError as e:
            raise ProviderError("elevenlabs", f"STT network error: {type(e).__name__}") from e
        if r.status_code != 200:
            raise ProviderError("elevenlabs", f"STT failed with HTTP {r.status_code}: {_err(r)}")
        j = r.json()
        words = j.get("words") or []
        if words and max((w.get("end") or 0) for w in words) > MAX_SECONDS:
            raise ProviderError("upload", "audio longer than 60 s", 413)
        return (j.get("text") or "").strip()


def _err(r: httpx.Response) -> str:
    try:
        d = r.json()
        det = d.get("detail", d)
        return str(det.get("message") if isinstance(det, dict) else det)[:150]
    except Exception:
        return r.text[:100]
