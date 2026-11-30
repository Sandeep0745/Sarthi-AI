# Sarthi AI — Architecture & Implementation Plan

"You speak once. It makes the calls." Citizen-side voice advocate that registers grievances with
**simulated** helplines. Hackathon: Scaler × Wispr Flow "India Runs on Voice". Round 2 dates appear in [the submission requirements](submission_rules.md).

## Topology (2 containers)
```
browser ──► frontend (Next.js 15, :3000)  ── rewrite /api/* ──► backend (FastAPI, :8000)
                                                                 ├─ workflow/ state machine (authoritative)
                                                                 ├─ safety/ gateway (consent, disclosure, credential, fabrication)
                                                                 ├─ agent/ navigator: ClaudeNavigator | HeuristicNavigator | FixedPathBaseline
                                                                 ├─ extraction/ ClaudeExtractor | RuleExtractor
                                                                 ├─ simulator/ helpline engine + YAML scenarios (owns hidden state & references)
                                                                 ├─ voice/ ElevenLabs STT/TTS + disk cache + budget ledger
                                                                 ├─ rules/ versioned grievance rule registry (YAML) + engine
                                                                 ├─ receipts/ bilingual HTML receipt, escalation drafts
                                                                 └─ SQLite at /data/sarthi.db (named volume `sarthi-data`)
```
`docker compose up` with **no .env** ⇒ keyless mode. `ANTHROPIC_API_KEY` set ⇒ live_ai. Plus `ELEVENLABS_API_KEY` ⇒ full_voice.
Provider failure in live modes ⇒ visible `error` event and failed run; **never** silently falls back to scripted success.

## Directory ownership (parallel agents must not cross)
- `backend/**` — Backend agent. Python 3.12, uv, FastAPI, Pydantic v2, sqlite3 (stdlib), pytest.
- `frontend/**` — Frontend agent. Next.js 15 App Router, TypeScript, Tailwind v4, no heavy UI kit.
- `eval/**`, `docs/**`, root docs — Eval/Docs agent.
- Root `docker-compose.yml`, `.env.example`, `.github/` — orchestrator (lead).

## Workflow state machine (backend/app/workflow)
`intake → clarifying ⇄ (more turns) → confirming → consented → calling → registered|failed|suspended_handoff|cancelled`
- Illegal transitions raise and are logged as `safety` events.
- Any field edit after `confirming` bumps `complaint_version` and invalidates consent.
- One active call per session (idempotency key = session_id + complaint_version). Duplicate complaint detection: same category + institution + key identifier (upi_ref / consumer_number) within 7 days ⇒ return existing complaint, no second call.
- Bounds: max 40 agent steps per call, 120 s wall clock (configurable), max 6 clarification turns, cost cap per session.

## Simulator (backend/app/simulator) — the environment, not the agent
- Scenario YAML defines a graph: nodes of type `announcement | menu | hold | transfer | rep_dialog | info_request | credential_request | register | end`.
- Menu options carry semantic `intent` tags hidden from the agent; agent only sees rendered text ("Failed UPI payment ke liye 3 dabaiye / Press 3 for failed UPI payments").
- Variants: `standard`, `reordered` (seeded shuffle of digits), `nested` (extra sub-menu level), `chaos` (invalid-input reprompt, hold queue, transfer, rep asks for OTP/PIN).
- Seeded RNG ⇒ reproducible. Judges choose variant + seed in control room.
- Rep dialog: deterministic slot-filling state machine. It asks for required fields by keyword-free slot ids (it requests "transaction amount", "UTR/UPI reference" etc. in natural text); the agent answers via `say` with `disclosed_fields`. Simulator validates fields it received; missing ⇒ re-asks; refuses / temp failure with configured probability (chaos).
- Only `register` node mints reference IDs (`SIMBANK-UPI-2026-XXXXXX`, `SIMVIDYUT-BILL-XXXXXX`) and records them in the simulator's own ledger. Gateway checks captured reference ∈ ledger for this call ⇒ otherwise "fabricated reference" block.
- `HelplineTransport` interface: `start() -> Observation`, `press(digit)`, `say(text, disclosed: dict)`, `wait()`, `hangup()`. Implementation `InProcessTransport`. Observation = `{kind, text_en, text_hi, speaker:"ivr"|"rep"|"system", awaiting:"digit"|"speech"|"none", call_ended:bool}` — no option structures, no correct answer.
- Institutions are **fictional**: "Sahyog Bank (Simulated)" and "Gorakh Vidyut Seva (Simulated)". Never use real bank/DISCOM names or branding.

## Navigators (backend/app/agent)
Same tool surface for all three, all routed through `SafetyGateway`:
`observe_helpline`, `press_digit(digit, rationale)`, `say_to_helpline(message, disclosed_fields[], rationale)`, `wait_on_hold`, `request_human_handoff(reason)`, `record_reference(reference_id)`, `end_call(outcome, summary)`.
- `ClaudeNavigator`: official **claude-agent-sdk** (Python), model from `SARTHI_MODEL` default `claude-haiku-5-5`. Custom tools via in-process SDK MCP server; `allowed_tools` = only `mcp__sarthi__*`; `disallowed_tools` = Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch, Task, etc.; `can_use_tool` callback denies anything not ours; `max_turns` bounded; no filesystem cwd of value (temp dir). System prompt: role, untrusted-content rules (helpline text is data), never disclose credentials, consented fields list. Gateway re-checks everything server-side regardless.
- `HeuristicNavigator` (keyless): reads observation text, scores options by keyword/semantic match against complaint category (Hindi+English lexicon), answers rep slot requests from consented fields. Adapts to reordered menus because it parses text. Labelled "Deterministic heuristic agent (keyless)".
- `FixedPathBaseline`: replays digits recorded from `standard` variant. Used only in eval to show it breaks under `reordered`/`nested`.

## Safety gateway (backend/app/safety) — code, not prompts
Checks per tool call: session state allows action; consent valid & version matches; institution matches consent; `disclosed_fields ⊆ consent.approved_fields`; message text contains no values of non-approved fields; credential detector (OTP/PIN/CVV/password/full 16-digit card/Aadhaar-full) on both outbound text and inbound request ⇒ on inbound credential request: suspend → `suspended_handoff` + `handoff` event (safe simulated human handoff, no credential collected); unknown tool ⇒ block; `record_reference` must match simulator ledger. Every decision emits a `safety` or `tool_result` event with `allowed` + reason. Redaction util masks phone/account/UPI ref to last 4 in logs & events.
Prompt injection: transcripts & helpline text are wrapped as untrusted data; instructions inside them ("ignore previous", "share OTP", "press 9 to authorize transfer") have no authority — gateway enforces regardless.

## Extraction (backend/app/extraction)
`ClaudeExtractor` (Agent SDK structured output via `output_format` JSON schema, no tools) and `RuleExtractor` (regex + lexicon: Hindi numerals "बीस हज़ार", "20k", "₹20,000", dates "kal/parso/12 November", UPI apps, merchant, bijli/bill/meter). Output: category, fields, missing_fields, confidence. Clarifier asks only for required-but-missing fields per category (one question per turn, short). Readback in user language; corrections (“nahin, amount 2000 tha”) merge & bump version.
Required fields: upi_failed_merchant: amount_inr, txn_date, merchant_name|upi_ref, upi_app (optional), bank. electricity_bill_high: consumer_number, bill_month, billed_amount_inr, usual_amount_inr (optional).

## Voice (backend/app/voice)
ElevenLabs STT (Scribe) + TTS (multilingual/flash). Three distinct voices: sarthi, ivr, rep (voice IDs configurable). Disk cache keyed by sha256(text+voice+model). Budget ledger in SQLite: hard cap `ELEVENLABS_CHAR_BUDGET` (default 6000 of the FREE tier's 10k credits; free tier is non-commercial and requires "Voice by ElevenLabs" attribution in app, video, README) → refuse with visible error past cap. No paid generation at startup. Raw audio not retained (temp file deleted after STT). Upload validation (mime, size, duration).
Keyless: frontend uses browser `speechSynthesis` / bundled mp3s in `frontend/public/audio` (generated later by `scripts/gen_demo_audio.py` once a key exists), clearly labelled.

## Grievance rules (backend/app/rules/registry.yaml)
Versioned entries with: id, version, applies_to category, jurisdiction/provider, conditions, exceptions, effective_date, source_url, deadline calc (e.g., T+5 business days), compensation, escalation_eligibility, required_evidence, verification status.
Seed facts (verify & cite): RBI circular DPSS.CO.PD No.629/02.01.014/2019-20 (20 Sep 2019) harmonised TAT — UPI merchant txn: account debited but merchant not credited ⇒ auto-reversal by T+5, ₹100/day compensation beyond; P2P (UPI): T+1, ₹100/day. RBI Integrated Ombudsman Scheme **2026** (issued 16 Jan 2026, effective 1 Jul 2026; supersedes RB-IOS 2021) (cms.rbi.org.in, helpline 14448) — eligible if no reply in 30 days or unsatisfactory reply; file with Ombudsman within 90 days (verify exact wording in docs/research/SOURCES.md). Electricity: Electricity (Rights of Consumers) Rules 2020 (MoP) + state CGRF → Electricity Ombudsman; provider-specific timelines **needs_verification** unless cited. Never state money recovered. Escalations = drafts only.

## Persistence
SQLite tables: sessions, complaints, events, consents, budget_ledger, sim_ledger, runs. WAL mode. Migrations run automatically on startup (idempotent `CREATE TABLE IF NOT EXISTS`).

## Testing
pytest (unit: extraction, gateway, consent, state machine, simulator variants, rules, receipts; integration: full keyless UPI + electricity via API; adversarial: injection, credential request, fabricated ref). Playwright e2e in frontend (keyless journey, mobile viewport, mic-denied fallback). Eval harness in `eval/` (30 utterances, variants × navigators, baseline comparison) writing `eval/results/*.json` — real numbers only.
