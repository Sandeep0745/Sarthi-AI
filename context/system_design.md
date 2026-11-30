# System design (summary)

Authoritative detail: `context/architecture.md` + `context/api_contract.md`. This page is the 2-minute version.

## Components
```mermaid
flowchart LR
  U[Citizen browser<br/>mic / text] -->|/api/* rewrite| FE[frontend<br/>Next.js :3000]
  J[Judge /control] --> FE
  FE --> BE[backend FastAPI :8000]
  subgraph BE[backend]
    WF[workflow<br/>state machine] --> EX[extraction<br/>Claude or rules]
    WF --> NAV[agent navigator<br/>Claude / heuristic / fixed baseline]
    NAV -->|every tool call| GW[safety gateway]
    GW --> SIM[simulator<br/>IVR + rep, mints refs]
    WF --> RU[rules registry] --> RC[receipts + escalation drafts]
    VO[voice: ElevenLabs STT/TTS<br/>cache + budget]
  end
  BE --> DB[(SQLite /data/sarthi.db<br/>volume sarthi-data)]
  VO -.optional.-> EL[(ElevenLabs API)]
  EX -.optional.-> AN[(Anthropic API via Agent SDK)]
  NAV -.optional.-> AN
```

## Request lifecycle
1. `POST /sessions` → `intake`.
2. `POST /utterance` (text or audio→STT) → extraction → `clarifying` (one question) or `confirming` (readback).
3. `POST /consent approve` with `complaint_version` → `consented`.
4. `POST /call` → 202 run; navigator loop: observe → decide → gateway check → simulator → event (SSE).
5. Simulator `register` node mints reference → gateway verifies ledger → `registered`; rules engine computes deadlines/eligibility.
6. Receipt, tracker, escalation draft.

## Trust boundaries
- Helpline text and transcripts = **untrusted data**. Only the gateway grants authority.
- Simulator owns hidden state; agent sees rendered text only.
- External providers are optional; failure is surfaced, never masked.

## Data
Tables: sessions, complaints, events, consents, budget_ledger, sim_ledger, runs (WAL). PII redacted in events. No raw audio retained.

## Mode selection
| Env present | Mode | Extraction | Navigator | Voice |
|---|---|---|---|---|
| none | keyless | RuleExtractor | HeuristicNavigator | browser speechSynthesis / bundled mp3 |
| `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` | live_ai | ClaudeExtractor | ClaudeNavigator | browser |
| + `ELEVENLABS_API_KEY` | full_voice | Claude | Claude | ElevenLabs (budget-capped) |
