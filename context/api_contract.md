# Sarthi API Contract (v1) — single source of truth between backend and frontend

Base URL: backend `http://backend:8000` inside compose; browser calls go through Next.js rewrite `/api/*` → backend `/api/*`.
All JSON. Times are ISO-8601 UTC. IDs are strings. Everything simulated is labelled `simulated: true`.

## Enums
- `Language`: `"hi" | "en"` (Hinglish input accepted under either)
- `ExecutionMode`: `"keyless" | "live_ai" | "full_voice"`
- `Category`: `"upi_failed_merchant" | "upi_failed_p2p" | "electricity_bill_high" | "unknown"`
- `SessionState`: `"intake" | "clarifying" | "confirming" | "consented" | "calling" | "suspended_handoff" | "registered" | "failed" | "cancelled"`
- `ComplaintStatus`: `"draft" | "registered" | "pending" | "resolved" | "failed" | "cancelled" | "escalation_eligible"`
- `ScenarioId`: `"bank_upi" | "electricity_bill"`; `IvrVariant`: `"standard" | "reordered" | "nested" | "chaos"` (chaos = invalid prompts + hold + transfer + credential request)

## Endpoints
`GET /api/health` → `{status:"ok", mode: ExecutionMode, providers:{claude:{live:bool, model:str|null}, elevenlabs:{live:bool, stt_model:str|null, tts_model:str|null}}, speech:{server_stt:bool, server_stt_provider:str|null, server_tts:bool, accepted_audio:[mime], browser_stt_accepted:true, max_audio_seconds:60}, budget:{elevenlabs_chars_used:int, elevenlabs_chars_limit:int}}`. Recording, recognition and playback are separate capabilities.

`POST /api/sessions` body `{language: Language, mode?: ExecutionMode}` → `Session`

`GET /api/sessions/{id}` → `Session`

`POST /api/sessions/{id}/utterance` — either JSON `{text:str, input_mode?: "typed"|"browser_stt"}` or multipart `audio` (webm/ogg/wav/mp3/mp4/m4a/aac, ≤ 2 MB, ≤ 60 s). `input_mode:"browser_stt"` marks a transcript from the browser's own recogniser (`stt_provider:"browser"`). Audio without a server STT key → 503 `{provider:"server_stt_unavailable"}`; empty transcript → 422 `empty_transcript`; the case is unchanged in both. Returns `TurnResult`.

`POST /api/sessions/{id}/consent` body `{decision: "approve"|"deny"|"cancel", complaint_version:int}` → `Session`.
  - Approve is only accepted via this explicit endpoint (UI button, or a voice utterance the backend classified as *unambiguous* approval which the UI then still confirms with a button). Version mismatch → 409.
`POST /api/sessions/{id}/revoke` → `Session` (stops running call, state → cancelled, consent revoked)

`POST /api/sessions/{id}/call` body `{scenario_variant?: IvrVariant, seed?: int}` → `202 {run_id}`; requires valid consent else 403 with `{error:"consent_required"}`.

`GET /api/sessions/{id}/events` — SSE stream of `AgentEvent` (`event: agent`, `data: <json>`). Replays past events on connect, then live. Sends `event: done` at terminal state.

`POST /api/sessions/{id}/handoff/resolve` body `{action:"resume"|"end"}` → `Session` (after credential-request suspension; resume continues WITHOUT the credential)

`GET /api/complaints` → `Complaint[]` ; `GET /api/complaints/{id}` → `Complaint`
`GET /api/complaints/{id}/receipt` → `text/html` bilingual printable receipt (download with `?download=1`)
`GET /api/complaints/{id}/escalation` → `EscalationDraft` (403-ish `{eligible:false, reason}` if not eligible)
`POST /api/complaints/{id}/status-query` body `{text?:str}` → `{spoken_text:str, audio_url:str|null, complaint:Complaint}` (voice tracking)

`GET /api/scenarios` → `[{id, institution_name, variants: IvrVariant[], description}]`
`POST /api/tts` body `{text, role:"sarthi"|"ivr"|"rep", language}` → `{audio_url:str|null, provider:"elevenlabs"|"cache"|"none"}` (none ⇒ frontend uses browser speechSynthesis and shows "browser voice" label)
`GET /api/audio/{hash}.mp3` → cached audio
`GET /api/metrics` → `{runs:int, completed:int, avg_latency_ms:..., provider_usage:{...}, eval_summary: object|null}`

## Shapes
```ts
Session = { id, language, mode: ExecutionMode, state: SessionState, complaint: ComplaintDraft|null,
            complaint_version: int, consent: Consent|null, missing_fields: string[],
            last_prompt: Prompt|null, complaint_id: string|null, created_at }
ComplaintDraft = { category: Category, institution: {id, name, simulated:true}|null,
  fields: { citizen_name?, phone_last4?, amount_inr?, txn_date?, upi_ref?, merchant_name?, upi_app?,
            consumer_number?, bill_month?, billed_amount_inr?, usual_amount_inr?, meter_reading?, description? },
  summary_hi: str, summary_en: str }
Consent = { id, complaint_version:int, institution_id, approved_fields: string[],
            permitted_actions: string[], granted_at, revoked_at: str|null, valid: bool }
Prompt = { text: str, language, audio_url: str|null, kind: "question"|"readback"|"info"|"outcome"|"error" }
TurnResult = { session: Session, transcript: str, transcript_redacted: bool, prompt: Prompt,
               extraction_provider: "claude"|"rules", stt_provider: "elevenlabs"|"none" }
AgentEvent = { seq:int, ts, type: "state"|"ivr"|"agent_action"|"tool_result"|"safety"|"consent"|"reference"|"handoff"|"outcome"|"error"|"metric",
  actor: "sarthi"|"ivr"|"rep"|"system"|"gateway", text: str, text_hi?: str,
  data?: object,   // e.g. {tool:"press_digit", args:{digit:"2"}, allowed:true, rationale:"Menu said '2 for UPI'"}
  audio_url?: str|null, simulated: bool }
Complaint = { id, session_id, category, institution:{id,name,simulated:true}, status: ComplaintStatus,
  reference_id: str|null, reference_simulated: true, fields: object, created_at, updated_at,
  history: [{ts, event, detail}], rules: RuleResult[], next_steps_hi: str[], next_steps_en: str[] }
RuleResult = { rule_id, title, source_url, effective_date, verification: "verified"|"needs_verification",
  deadline: str|null, escalation_eligible_after: str|null, required_evidence: string[], explanation_en, explanation_hi }
EscalationDraft = { eligible: bool, reason, channel_name, channel_url, draft_en, draft_hi, attachments: string[], is_draft_only: true }
```


## Phase 2 additions (consent preview, voice intents)
- `GET /api/sessions/{id}/consent-preview` → `ConsentPreview {session_id, complaint_version, digest, institution{id,name,name_en,name_hi,simulated}, fields[{key,label_en,label_hi,value,display_en,display_hi}], withheld[], permitted_actions[{key,label_en,label_hi}], never[], spoken, spoken_en, spoken_hi}`. 409 `not_ready` outside a complete `confirming` case. This one object is the consent screen, the spoken readback, the approval (`approved_fields` = `fields[].key`) and the gateway's disclosure list. `description` and unknown keys are always `withheld`.
- `POST /api/sessions/{id}/consent` accepts `{preview_digest?, via?: "button"|"voice", utterance?}`. A digest that no longer matches → 409 `stale_preview`. `via:"voice"` needs the digest (422 `preview_required`) and a deliberate phrase naming the permission or call (422 `not_deliberate`; a bare "haan" never qualifies). `Consent` records `preview_digest` and `via`.
- `TurnResult.voice_intent` ∈ `approve|deny|ambiguous|repeat|stop`. In `confirming`, "haan, sahi hai" returns `voice_intent:"approve"`, `prompt.kind:"consent"` and `consent_preview` (it never grants consent). "dobara" repeats the last prompt; "ruko" stops without changing the case.
- A correction in `confirming` prefixes the prompt with what changed ("राशि (₹) ₹20,000 से बदलकर ₹2,000 किया।"), bumps `complaint_version` and invalidates any earlier consent.
- `Prompt.speak` (optional): what to say aloud when it differs from the text, e.g. the outcome reference read digit by digit with leading zeros.
