# Voice pipeline

## Citizen side (input)
1. Browser records (MediaRecorder, webm/opus). Push-to-talk, large button, visible level meter. Text box always available.
2. `POST /api/sessions/{id}/utterance` multipart `audio` — validate mime, ≤2 MB, ≤60 s.
3. full_voice: ElevenLabs STT (Scribe), language hint `hi`/`en`; temp file deleted after transcription.
   keyless/live_ai: no server STT → frontend shows text box (Web Speech API dictation optional, labelled "browser").
4. Transcript shown back to the citizen (redacted where needed) before anything acts on it.

## Output (Sarthi, IVR, rep voices)
- `POST /api/tts {text, role, language}` → `{audio_url, provider}`.
- Three distinct voices: `sarthi` (warm, calm), `ivr` (flat, recorded-menu), `rep` (conversational). Voice IDs configurable.
- Cache: sha256(text + voice + model) → `/api/audio/{hash}.mp3`. Same IVR prompt is never paid for twice.
- Budget: `ELEVENLABS_CHAR_BUDGET` (default **6000** of the free tier's 10,000 monthly credits). Ledger in SQLite; past cap ⇒ visible "voice budget reached" and browser-voice fallback **labelled** as such. No generation at startup.
- provider `none` ⇒ frontend uses `speechSynthesis` (hi-IN if available) and shows "browser voice".
- Keyless demo audio: bundled mp3s in `frontend/public/audio`, generated once by `scripts/gen_demo_audio.py` when a key exists; labelled.

## Budget planning (free tier ≈ 10k chars)
| Use | Est. chars |
|---|---|
| Pre-generated IVR + rep lines for 2 scenarios × 4 variants (cached) | ~2,500 |
| Sarthi prompts for recorded demo | ~1,500 |
| Live judge runs headroom | ~2,000 |
| Reserve (not spendable by app) | ~4,000 |
Estimates only — measure actual from ledger and update.

## Licensing
ElevenLabs free plan: non-commercial with attribution (`docs/research/SOURCES.md` S50). Show "Voice by ElevenLabs" in app footer, video credits and README.

## Latency targets (to be measured, not claimed)
STT < 3 s for 10 s clip; TTS first audio < 1.5 s (cache hit ≈ instant).

## Note
`context/architecture.md` still says budget default 18000 / 30k credits — superseded by 6000 / 10k free tier (`.env.example`).
