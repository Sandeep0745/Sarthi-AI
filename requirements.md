# Requirements

IDs are referenced from `CLAIMS.md` and tests. MUST = demo-blocking. SHOULD = judged quality. COULD = stretch.

## Functional
| ID | Pri | Requirement |
|---|---|---|
| FR-01 | MUST | Start session in `hi` or `en`; accept text utterance; accept audio (webm/ogg/wav/mp3 ≤2 MB, ≤60 s) when voice provider live. |
| FR-02 | MUST | Classify into `upi_failed_merchant`, `upi_failed_p2p`, `electricity_bill_high`, `unknown`; extract fields incl. Hindi numerals ("बीस हज़ार"), "20k", relative dates ("kal"). |
| FR-03 | MUST | Ask one short question per turn only for required-but-missing fields; ≤6 clarification turns. |
| FR-04 | MUST | Bilingual readback; spoken corrections merge and bump `complaint_version`. |
| FR-05 | MUST | Consent only via explicit endpoint/button, bound to version + institution + approved fields; revocable at any time. |
| FR-06 | MUST | Agent navigates simulated IVR (`standard`, `reordered`, `nested`, `chaos`) using only rendered text; streams every action via SSE. |
| FR-07 | MUST | Inbound credential request ⇒ suspend, safe simulated human handoff; resume continues without credential. |
| FR-08 | MUST | Reference ID accepted only if minted by simulator for this call; labelled simulated. |
| FR-09 | MUST | Outcome: complaint record, applicable rules (with source URL, effective date, verification status), next steps hi/en. |
| FR-10 | SHOULD | Bilingual printable HTML receipt. |
| FR-11 | SHOULD | Escalation draft (RBI CMS / electricity CGRF) when eligible; always "draft only". |
| FR-12 | SHOULD | Tracker list/detail; spoken status query. |
| FR-13 | SHOULD | Judges' control room: pick scenario, variant, seed; see gateway decisions. |
| FR-14 | SHOULD | Duplicate detection (same category + institution + key id within 7 days). |
| FR-15 | COULD | Metrics endpoint with run latency and eval summary. |

## Non-functional
| ID | Pri | Requirement |
|---|---|---|
| NFR-01 | MUST | `docker compose up --build` on a clean machine; zero env ⇒ keyless and fully usable. |
| NFR-02 | MUST | Live-mode provider failure ⇒ visible error; never silent scripted success. |
| NFR-03 | MUST | No secrets in repo; `.env` optional; keys only via env. |
| NFR-04 | MUST | ElevenLabs spend capped by `ELEVENLABS_CHAR_BUDGET` (default 6000 of 10k free credits); no generation at startup; cache by hash. |
| NFR-05 | MUST | Agent bounds: ≤40 steps/call, ≤120 s, tool allowlist `mcp__sarthi__*` only. |
| NFR-06 | MUST | PII masked to last 4 in logs/events; raw audio deleted after STT. |
| NFR-07 | SHOULD | Mobile-first UI usable at 360 px; text ≥18 px; Devanagari renders correctly. |
| NFR-08 | SHOULD | Reproducible eval (seeded) writing `eval/results/*.json`. |
| NFR-09 | SHOULD | Attribution for ElevenLabs free tier visible (SOURCES S50). |

## Submission
See `context/submission_rules.md`; verification status in `docs/VERIFICATION.md`.
