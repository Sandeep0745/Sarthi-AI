# Sarthi AI — सारथी

> **You speak once. Sarthi makes the call.** · आप एक बार बोलिए। कॉल सारथी करेगा।

Sarthi is a voice-first, citizen-side grievance assistant. A citizen describes a problem once, in Hindi, Hinglish, English or
one of 10 more Indian languages. Sarthi structures the complaint, asks only what is missing, reads it back, takes explicit
permission for exactly what will be shared, then navigates a helpline's phone menu and representative on the citizen's behalf,
brings back a verified reference number, and explains the citizen's rights and next steps.

> **All helplines, institutions and reference numbers are SIMULATED.** "Sahyog Bank (Simulated)" and "Gorakh Vidyut Seva
> (Simulated)" are fictional. Sarthi places no real calls and files nothing with any authority. Registered ≠ resolved ≠ refunded.

Built by **Team HashForge** for the Scaler × Wispr Flow **"India Runs on Voice"** hackathon.

## Demo video

[![Sarthi AI demo walkthrough (2:55)](https://img.youtube.com/vi/2zWTf4rXgRw/hqdefault.jpg)](https://youtu.be/2zWTf4rXgRw)

**Watch on YouTube:** https://youtu.be/2zWTf4rXgRw (2:55)

<!-- VOICE-EDIT README: dictate the final "Why Sarthi" paragraph below (replace the text between the markers). -->
**Why Sarthi.** Helplines make people press numbers, wait on hold and repeat themselves; it is hardest for older and
less-literate citizens. Sarthi lets a citizen say the problem once, checks it back with them, asks permission for exactly what
will be shared, and makes the call for them.
<!-- /VOICE-EDIT README -->

## Live demo

Public, no login and no API keys needed. Every helpline, institution and reference number is simulated.

| What | Link |
|---|---|
| Home | https://sarthi-ai-amber.vercel.app |
| File a complaint by voice (citizen flow) | https://sarthi-ai-amber.vercel.app/file |
| Sarthi Shield demo (scam helpline) | https://sarthi-ai-amber.vercel.app/file?helpline=scam |
| Adaptive IVR demo (changed menu / chaotic helpline) | [reordered](https://sarthi-ai-amber.vercel.app/file?helpline=reordered) · [chaos](https://sarthi-ai-amber.vercel.app/file?helpline=chaos) |
| My complaints (tracker) | https://sarthi-ai-amber.vercel.app/complaints |
| Judge Control Room (timeline, metrics, Shield evaluation, usability) | https://sarthi-ai-amber.vercel.app/control |
| Backend health | https://sarthi-ai-backend-production.up.railway.app/api/health |
| Demo video | https://youtu.be/2zWTf4rXgRw |
| Source code | https://github.com/Sandeep0745/Sarthi-AI |

The hosted demo uses the rules-based keyless agent with ElevenLabs server speech (budget-capped); browser speech is the
fallback. Complaints are private to each browser.

## Quickstart
```bash
docker compose up
```
No `.env`, no API keys, no other installs. The first run builds both images (a few minutes).

| Page | URL |
|---|---|
| Citizen app (file a complaint) | http://localhost:3000/file |
| Judge Control Room | http://localhost:3000/control |
| Health check (shows `"mode": "keyless"`) | http://localhost:8000/api/health |

**Without Docker** (Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22), in two terminals:
```bash
cd backend && uv sync && uv run uvicorn app.main:create_app --factory --port 8000
cd frontend && npm ci && npm run build && BACKEND_URL=http://localhost:8000 npx next start -p 3000
```
PowerShell: `$env:BACKEND_URL="http://localhost:8000"; npx next start -p 3000`.

## Demo (about two minutes)
1. Open `/file` in Chrome. The line under the mic says where your voice goes (the browser's own speech recognition, no key).
2. Tap the mic and say: *"Kal PhonePe se Sharma Kirana Store ko bees hazaar rupaye bheje, paise kat gaye par dukaan ko nahi mile."*
   Sarthi asks only for the missing bank.
3. Correct it: *"Nahi, bees hazaar nahi, do hazaar rupaye."* The amount becomes ₹2,000 and Sarthi says what changed.
4. *"Haan, sahi hai"* opens the permission preview (destination, exact details, actions). A bare "haan" is never permission:
   press the green button.
5. Sarthi navigates the simulated helpline; the verified reference is read out digit by digit and printed on the receipt.
6. Try **`/file?helpline=scam`**: the simulated representative asks for a refund fee and a remote-access app, and Sarthi Shield
   stops the call. Pick **ਪੰਜਾਬੀ** (or Tamil, Bengali…) in the language menu to repeat in another language.

Typing works everywhere voice does. Full judge path: [`docs/JUDGE_WALKTHROUGH.md`](docs/JUDGE_WALKTHROUGH.md).
Demo video (2:55): [YouTube](https://youtu.be/2zWTf4rXgRw) · local copy [`video/Sarthi_AI_walkthrough_2m55s.mp4`](video/Sarthi_AI_walkthrough_2m55s.mp4).

## Features
- **Voice-first, no paid key:** browser speech recognition (`hi-IN`, `en-IN` and each Indian locale), route shown before you
  speak, fallbacks (silence, denied mic, no recogniser) that keep the case; optional ElevenLabs server STT/TTS.
- **Understands natural complaints:** Hindi numerals, Hinglish, relative dates, corrections such as "not twenty thousand, two
  thousand"; asks one question at a time, only for missing facts.
- **Exact, revocable consent:** one server-side permission preview is shown, spoken, approved by digest and enforced by the
  safety gateway; any change invalidates earlier permission.
- **Adaptive helpline navigation:** reads changed menus instead of replaying key presses; records only references the
  helpline's own ledger confirms; recovers from restarts and dropped lines without filing twice.
- **Sarthi Shield:** stops OTP/PIN requests, fake refund fees, QR/collect scams, remote-access apps, suspicious transfers,
  phishing links, personal-chat redirection and social engineering; ignores instructions aimed at the AI. The citizen sees the
  request, category, risk, action blocked, information protected, next steps (1930 / cybercrime.gov.in) and the audit entry.
- **11 Indian languages + English:** Hindi, Punjabi, Marathi, Bengali, Gujarati, Tamil, Telugu, Kannada, Malayalam, Odia,
  Assamese; switch language mid-case without losing the complaint.
- **After the call:** RBI and electricity grievance rules with deadlines and sources, bilingual receipt, tracker, escalation
  draft when eligible; cases scoped to each browser profile.
- **Judge Control Room:** live event stream, safety decisions, metrics, Shield evaluation and a usability dashboard.

## Architecture
```mermaid
flowchart LR
  B[Browser · speech recognition] --> FE[frontend · Next.js :3000]
  FE -->|/api/*| BE[backend · FastAPI :8000]
  BE --> WF[workflow state machine + consent]
  WF --> EX[extraction: rules / Claude]
  WF --> NAV[navigator: heuristic / Claude Agent SDK]
  NAV --> GW[safety gateway + Sarthi Shield]
  GW --> SIM[simulated helpline · reference ledger]
  WF --> RU[grievance rules] --> RC[receipts · escalation drafts]
  BE --> DB[(SQLite volume)]
  BE -.optional.-> EL[(ElevenLabs STT/TTS)]
  BE -.optional.-> AN[(Anthropic Claude)]
```
Safety is enforced in code (`backend/app/safety`), never only in prompts: disclosure is limited to approved fields, credential
requests suspend the call, helpline speech has no authority over the agent, and only ledger-verified references are accepted.
Details: [`context/architecture.md`](context/architecture.md), [`context/api_contract.md`](context/api_contract.md).

## Technology stack
| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS 4, browser Web Speech API |
| Backend | Python 3.12, FastAPI, Pydantic, SQLite, uv |
| AI (optional) | Claude via Claude Agent SDK (`claude-haiku-5-5`); keyless rule engine by default |
| Voice (optional) | ElevenLabs Scribe v2 (STT), Flash v2.5 (TTS), budget-capped and cached |
| Testing | pytest, Playwright, evaluation harness in `eval/` |
| Delivery | Docker Compose (keyless by default), GitHub Actions CI |

## Modes and configuration
| Mode | Needs | Understanding and navigation | Voice |
|---|---|---|---|
| `keyless` (default) | nothing | local rules + deterministic navigator | browser recognition and voice |
| `live_ai` | `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` | Claude (tools restricted to Sarthi's gated tools) | browser |
| `full_voice` | Claude credential + `ELEVENLABS_API_KEY` | Claude | ElevenLabs |

All variables are optional; copy `.env.example` to `.env` and use placeholders such as `<your-anthropic-api-key>`. Never commit
`.env`. If a live provider fails, Sarthi shows an error; it never fakes success.

| Variable | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` / `CLAUDE_CODE_OAUTH_TOKEN` | Claude for understanding and navigation (`live_ai`) | unset → local rules |
| `SARTHI_MODEL` | Claude model | `claude-haiku-5-5` |
| `ELEVENLABS_API_KEY` | Server STT/TTS | unset → browser speech |
| `ELEVENLABS_CHAR_BUDGET` | Hard cap on TTS characters | `6000` |
| `ELEVENLABS_STT_MODEL` / `ELEVENLABS_TTS_MODEL` | ElevenLabs models | `scribe_v2` / `eleven_flash_v2_5` |
| `ELEVENLABS_VOICE_SARTHI` / `_IVR` / `_REP` | Voice ids for Sarthi, the simulated IVR and representative | built-in ids |
| `SARTHI_TRANSPORT` / `SARTHI_TESTLINE_URL` | `testline` routes UPI calls to the optional team test helpline | `simulator` / `http://testline:8090` |
| `TESTLINE_MENU` / `TESTLINE_DROP_AFTER_REGISTER` | Test helpline menu and drop-after-registration switch | `standard` / `0` |
| `SARTHI_CORS_ORIGINS` | Allowed browser origins | `http://localhost:3000` |
| `SARTHI_RATE_LIMIT_PER_MIN`, `SARTHI_MAX_STEPS`, `SARTHI_CALL_TIMEOUT_S`, `SARTHI_STEP_DELAY_S` | Limits and pacing | `60`, `40`, `120`, `0.5` |
| `SARTHI_DB_PATH` / `SARTHI_AUDIO_DIR` | SQLite file and TTS cache | `/data/sarthi.db`, `/data/audio` in Docker |
| `BACKEND_URL` (frontend) | Where `/api` is proxied | `http://backend:8000` in Docker |

Optional test helpline (separate service, text protocol, no audio): `docker compose --profile testline up` with
`SARTHI_TRANSPORT=testline` — see [`docs/TESTLINE.md`](docs/TESTLINE.md).

### Production deployment

The Next.js frontend runs on Vercel and proxies `/api/*` to the FastAPI backend, which runs from `backend/Dockerfile` on Railway
with a persistent volume at `/data` for SQLite. The backend holds live calls as in-process tasks and streams events over SSE,
so it needs a long-running container rather than serverless functions.

| Where | Variable | Value |
|---|---|---|
| Vercel | `BACKEND_URL` | the backend's public URL |
| Railway | `PORT` | `8000` |
| Railway | `SARTHI_CORS_ORIGINS` | the Vercel URL |
| Railway | `SARTHI_TRUST_FORWARDED` | `1` (rate limit per real client IP behind the proxies) |
| Railway | `SARTHI_RATE_LIMIT_PER_MIN` | `30` |
| Railway (optional) | `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`, `ELEVENLABS_API_KEY` | enables live AI / server voice, capped at $0.50 of Claude per session and by `ELEVENLABS_CHAR_BUDGET` |

Deploy the backend with `railway up --no-gitignore` from `backend/` (`.railwayignore` keeps local caches out) and the
frontend with `vercel --prod` from `frontend/`.

## Evaluation results
Measured on simulated helplines and developer-written text; raw files in `eval/results/`, index in
[`docs/EVALUATION.md`](docs/EVALUATION.md), claim-by-claim status in [`CLAIMS.md`](CLAIMS.md).

| What | Result |
|---|---|
| Helpline navigation, same menus and seeds (4 menu variants × 2 scenarios × 3 seeds) | adaptive **24/24** vs fixed script **8/24**; changed menus 18/18 vs 2/18; 0 duplicate references |
| Live Claude navigator matrix | 16/16; model cost $0.0308 total (~$0.002 per call) |
| Complaint extraction, keyless, 30 utterances | category 96.7%; field precision / recall 89.4% / 80.8% |
| Sarthi Shield, untouched held-out set (26 unsafe + 18 legitimate, labels committed before any run) | accuracy **95.5%**, precision 100%, recall 92.3%, F1 96.0%, false positives 0/18 (was 70.5% / 93.3% / 53.8% / 68.3%) — [method](docs/SHIELD_EVALUATION.md) |
| Languages | UPI and electricity complaints written in all 12 languages pass automated tests — [matrix](docs/LANGUAGES.md) |
| Usability dashboard | **synthetic demonstration data only**, labelled as such; real participant testing pending — [protocol](docs/USABILITY_TEST.md) |

Total cost per completed case is not measured end to end, so it is not quoted. Keyless mode uses no paid service.

## Tests
```bash
cd backend && uv run pytest -q                      # 313 passed, 2 deselected (live-provider tests)
cd frontend && npm run build && npx playwright test  # 12/12 (mock API)
cd frontend && npm run test:e2e:real                 # 12/12 (real keyless backend)
uv run --project backend python eval/verify_release.py   # release smoke check against a running backend: 14/14
```
Browser tests use a scripted speech recogniser: they prove the wiring, not recognition accuracy. Latest run:
[`docs/VERIFICATION.md`](docs/VERIFICATION.md).

## Known limitations
- Simulated helplines only; no telephony and no real institutions. Two complaint types (failed UPI, high electricity bill).
- Sarthi Shield is rule-based; new phrasings can slip through (two misses remain on the held-out set).
- Strings in the 10 regional languages are drafts tested with written text; no fluent speaker has verified a spoken journey yet.
- Browser speech recognition depends on the browser (Chrome uses Google's service, Safari Apple's; Firefox has none and shows
  the typing route). Real-phone microphone verification is pending ([`docs/PHONE_CHECK.md`](docs/PHONE_CHECK.md)).
- No real participant usability results yet; the dashboard shows labelled synthetic data.
- Grievance rules are a curated snapshot with sources; not legal advice.

## Built with Wispr Flow
Wispr Flow is the team's development dictation tool; the app itself does not use it and needs no Wispr key. **Verified
contribution so far: none** — no screenshot or recording is in the repository yet, so no specific dictated work is claimed.
The evidence log, five prompts to dictate and capture steps are in [`docs/built-with-wispr.md`](docs/built-with-wispr.md);
evidence files go in [`docs/evidence/wispr/`](docs/evidence/wispr/README.md).

## Repository layout
```
backend/    FastAPI app, safety gateway, simulator, i18n, optional test helpline (testline/), tests
frontend/   Next.js citizen app and Judge Control Room, Playwright tests
eval/       evaluation harness, datasets, results, usability data
deck/       pitch deck (PDF + HTML source)
docs/       judge walkthrough, evaluation reports, languages, safety, usability, Wispr evidence
context/    architecture, API contract, design notes
video/      2:55 demo walkthrough
```
Pitch deck: [`deck/Sarthi_AI_Deck.pdf`](deck/Sarthi_AI_Deck.pdf) (20 pages; source `deck/web/index.html`, re-render with
`cd frontend && node scripts/render-deck.mjs`).

---
Voice by ElevenLabs (optional `full_voice` mode). All institutions, helplines and reference numbers are simulated.
