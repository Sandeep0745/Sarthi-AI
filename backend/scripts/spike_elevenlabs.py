"""Spike: tiny TTS (2 short phrases) + STT round trip using the app's VoiceService. Spends < 50 ELEVENLABS chars.
Run: set -a; . ../.env; set +a; uv run python scripts/spike_elevenlabs.py"""
import asyncio, json, os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pathlib import Path
from app.config import Settings
from app.db import Database
from app.voice.elevenlabs import VoiceService


async def main():
    tmp = tempfile.mkdtemp()
    s = Settings.load(env={**os.environ, "SARTHI_DB_PATH": f"{tmp}/s.db", "ELEVENLABS_CHAR_BUDGET": "300"})
    v = VoiceService(s, Database(s.db_path))
    out = {"tts_model": s.el_tts_model, "stt_model": s.el_stt_model, "voices": s.voices}
    for name, text, role, lang in [("hi", "नमस्ते, मैं सारथी हूँ।", "sarthi", "hi"), ("en", "Hello, I am Sarthi.", "ivr", "en")]:
        t0 = time.monotonic()
        url, prov = await v.tts(text, role, lang)
        ms = int((time.monotonic() - t0) * 1000)
        data = (Path(s.audio_dir) / url.split("/")[-1]).read_bytes()
        t1 = time.monotonic()
        transcript = await v.stt(data, "audio/mpeg")
        out[name] = {"chars": len(text), "tts_ms": ms, "bytes": len(data), "provider": prov, "stt_ms": int((time.monotonic() - t1) * 1000), "transcript": transcript}
    out["chars_spent"] = v.chars_used()
    print(json.dumps(out, ensure_ascii=False, indent=2))

asyncio.run(main())
