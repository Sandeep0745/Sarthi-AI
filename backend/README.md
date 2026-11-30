# Sarthi AI backend

FastAPI + Pydantic v2 + stdlib SQLite (WAL). Implements `context/api_contract.md`. All institutions are fictional and simulated
("Sahyog Bank (Simulated)", "Gorakh Vidyut Seva (Simulated)"). It never claims money was recovered; escalations are drafts only.

## Run
```
uv sync
uv run uvicorn app.main:create_app --factory --port 8000      # DB at ./data/sarthi.db locally, /data/sarthi.db in Docker
docker build -t sarthi-backend backend && docker run -p 8000:8000 -v sarthi-data:/data sarthi-backend
```
## Test
```
uv run pytest -q                  # keyless, offline, 87 tests
set -a; . ../.env; set +a; uv run pytest -m live -q     # opt-in: real Claude journeys (spends cents)
uv run python scripts/spike_agent_sdk.py                # Agent SDK auth/model/structured output/tool/denial/latency
uv run python scripts/spike_elevenlabs.py               # ~41 chars of TTS + STT round trip
```
## Modes
No keys => `keyless` (HeuristicNavigator + RuleExtractor). `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` => `live_ai`
(ClaudeNavigator + ClaudeExtractor via `claude-agent-sdk`; the wheel bundles the Claude Code CLI). Plus `ELEVENLABS_API_KEY` => `full_voice`.
ElevenLabs alone gives keyless agent + real voice. `/api/health` reports each provider. A live-provider failure is an HTTP 502 / `error`
event and a failed run, never a scripted success.

## Env vars (default)
| var | default |
|---|---|
| `SARTHI_DB_PATH` | `/data/sarthi.db` if /data writable, else `./data/sarthi.db` |
| `SARTHI_AUDIO_DIR` | `<db dir>/audio` |
| `SARTHI_CORS_ORIGINS` | `http://localhost:3000` (comma separated) |
| `ANTHROPIC_API_KEY` / `CLAUDE_CODE_OAUTH_TOKEN` | unset (either enables live_ai) |
| `SARTHI_MODEL` | `claude-haiku-5-5` |
| `ELEVENLABS_API_KEY` | unset |
| `ELEVENLABS_CHAR_BUDGET` | `6000` (hard cap on TTS characters; cache hits are free) |
| `ELEVENLABS_STT_MODEL` / `ELEVENLABS_TTS_MODEL` | `scribe_v2` / `eleven_flash_v2_5` |
| `ELEVENLABS_VOICE_SARTHI` / `_IVR` / `_REP` | Sarah / Matilda / Daniel (free-tier premade voices) |
| `SARTHI_MAX_STEPS` / `SARTHI_CALL_TIMEOUT_S` | `40` / `120` |
| `SARTHI_STEP_DELAY_S` | `0.5` (pacing between agent steps so the UI can show them live) |
| `SARTHI_RATE_LIMIT_PER_MIN` | `60` per IP (utterance, tts, call, status-query) |
| `SARTHI_EVAL_SUMMARY` | optional path to eval summary JSON for `/api/metrics` |
| `SARTHI_ENABLE_TEST_HOOKS` | unset. `=1` enables `POST /call` body `navigator:"baseline"` and `test_hooks:{fake_reference, inject_text}` |

Free-tier ElevenLabs requires attribution: `/api/health` returns `providers.elevenlabs.attribution = "Voice by ElevenLabs"`.
Layout: `app/{workflow,safety,simulator,agent,extraction,rules,receipts,voice}`; scenarios in `app/simulator/scenarios/*.yaml`; rules in `app/rules/registry.yaml`.
