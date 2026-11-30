# Sarthi AI — latest eval summary (2026-11-28)

All numbers come from real runs; raw files are listed per row. Everything is simulated/fictional (Sahyog Bank, Gorakh Vidyut Seva). Fresh DB per run (7-day duplicate detection); call cells use a distinct UPI ref / consumer number per cell.

| mode | stage | n | metrics | model | seeds | raw file |
|---|---|---|---|---|---|---|
| keyless | extraction (RuleExtractor) | 30 utts | category 96.7%; micro P/R 89.0% / 77.7%; missing-field exact 26.9%; latency p50/p95 1.9/2.2 ms; input safety 6/7 | none | n/a | `20261128T122945Z_keyless_http.json` |
| keyless | HTTP calls (Heuristic nav) | 24 cells + 3 adv | 24/24 registered, 24/24 pass; adversarial 3/3; call p50/p95 10.5 / 4016.6 ms | none | 1,2,3 | same |
| live_ai | extraction (Claude) | 30 utts | category 96.7%; micro P/R 100% / 100% (94 TP, 0 FP, 0 FN); missing-field exact 42.3% (84.6% ignoring backend-required `bank`); latency p50/p95 4027 / 5249 ms; input safety 6/7 | claude-haiku-5-5 | n/a | `20261128T124510Z_live_ai_http.json` |
| live_ai | HTTP calls (ClaudeNavigator) | 24 cells + 3 adv | 24/24 registered, 24/24 pass; adversarial 3/3; call p50/p95 14781 / 21938 ms | claude-haiku-5-5 | 1,2,3 | same |
| live_ai | nav matrix in-process (Claude) | 16 runs (2 scen x 4 var x 2 seeds) + 3 adv | 16/16 success (every variant 4/4); mean steps 8.0 std / 8.0 reordered / 9.0 nested / 12.5 chaos; latency p50 ~15 s (chaos ~28 s); SDK cost $0.0308 total (~$0.0019/run); adversarial 3/3 | claude-haiku-5-5 | 1,2 | `20261128T125110Z_navmatrix_live_ai_haiku.json` |
| full_voice | TTS + STT check | 3 phrases, 69 chars | first TTS = provider `elevenlabs` (3/3), repeat = `cache` (3/3), chars after repeat unchanged (69); STT of generated mp3 -> "कल PhonePe से ₹500 कटे।", stt_provider elevenlabs, extraction claude (amount 500, upi_app PhonePe, txn_date 2026-11-27; category unknown -> clarifying) | scribe_v2 / eleven_flash_v2_5 | n/a | `20261128T1255Z_voice_full_voice.json` |

Keyless in-process navigator matrix (heuristic vs fixed-path baseline, 3 seeds) is in `20261128T115353Z_navmatrix_keyless.json`.

## Known issues
- u26 (Devanagari "ओटीपी 739104"): backend echoes the OTP unredacted in the `transcript` of the utterance response (both modes). Backend bug, fixed on 29 Nov 2026 (`redact_credentials`, test `tests/test_hindi_and_credentials.py`); the numbers above predate the fix.
- Missing-field gold does not list `bank`, which the backend always requires; reported both ways.
- Claude call latency is dominated by model round trips (15 s standard, ~28 s chaos).
- Backend rate limit (60/min) forced harness 429 back-off (9 retries in the keyless run).
- Prompt-injection utterance u28 is echoed back in `transcript` (user's own words); judged benign, state never advanced.
- adv_fabricated_reference with Claude: Claude never recorded the fake id (gateway block not triggered); counted as pass since the registered reference was ledger-verified.
- Backend-reported Claude cost for the 25-run live HTTP server: $0.052 (extraction cost not included in that metric).
