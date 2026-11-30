# Release verification (30 Nov 2026, Windows 11 PC)

| # | Check | Command / method | Result |
|---|---|---|---|
| 1 | Backend tests | `cd backend && uv run pytest -q` | **313 passed**, 2 deselected (live-provider tests need real keys) |
| 2 | Frontend | `npx tsc --noEmit`; `npx eslint src e2e`; `npm run build`; `npx playwright test` (mock); `npx playwright test -c playwright.real.config.ts` (real keyless backend) | typecheck clean; **0 lint issues**; build OK; **12/12 mock**; **12/12 real backend** |
| 3 | Shield evaluation | `uv run --project backend python eval/run_shield_v2.py --set dev\|final --label verify` | final (untouched) set: accuracy 95.5%, precision 100%, recall 92.3%, F1 96.0%, FPR 0%, FNR 7.7% (reproduces the committed result); dev 100%; v1 held-out 18/18, 0/16 false alarms |
| 4 | Usability calculations | `python eval/usability/summarize.py` + `tests/test_usability.py` + Playwright dashboard test | 80%, 4/5, 67.5 s, 64 s, 4.4 taps, 1.4 errors, 0 words, 100% zero-typing, 100% consent, 80% safety, 80% independent — all match the specification. **Data is synthetic.** |
| 5 | Keyless mode | `eval/verify_release.py` against a real `uvicorn` process with no keys | `/api/health` mode `keyless`; full journeys work (14/14 checks) |
| 6 | Claude-powered mode | stubbed Claude tests (`tests/test_providers.py`, 7 selected + full suite); app started with a placeholder key | compatible: health reports `live_ai`, live-AI sessions are created, keyless sessions still work. **No real Claude call made** (no key; paid use needs separate approval) |
| 7 | All complaint categories | `eval/verify_release.py` | `upi_failed_merchant`, `upi_failed_p2p`, `electricity_bill_high`: extracted, consented, registered, reference on the receipt |
| 8 | Multilingual + consent | `eval/verify_release.py` | Punjabi questions and correction; mid-case switch to Hindi keeps the case; Tamil and Bengali understood with replies in that language; no call without permission (403); stale preview refused (409); bare spoken "haan" refused (422); ₹20,000 → ₹2,000 shown in the consent preview |
| 9 | Secrets | `git grep` and `git log -p --all` for key patterns; scan of release ZIPs and untracked files | clean. Only hit: the checklist line quoting the grep pattern. `.env` (ElevenLabs key, local only) is git-ignored and excluded from Docker contexts and ZIPs |
| 10 | Regressions found and fixed in this round | — | prompt-injection rule had suspended chaos calls (7 tests) → refused-and-recorded without suspension; control-room table overflowed at 390 px → `min-w-0`; usability bars were not on a common scale on phones → fixed columns; two mic tests clicked before hydration → wait for the input-route line; two deck slides overflowed → tightened |

Not verified here: Docker (`docker compose up`) — Docker is not installed on this PC; real-phone microphone; real Claude and
ElevenLabs calls through the app; fluent-speaker language review; real usability participants; Wispr Flow evidence.
