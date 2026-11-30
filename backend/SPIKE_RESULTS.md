# Spike results (real measurements, 2026-11-28)

## Claude Agent SDK (`claude-agent-sdk` 0.2.189)
- The pip wheel **bundles the Claude Code CLI** (`_bundled/claude`, CLI 2.1.332, ~400 MB). No node/npm needed; the Docker image is ~2.2 GB because of it.
- Auth tested with `CLAUDE_CODE_OAUTH_TOKEN` (reported by /api/health as `auth: oauth_token`); the code passes it (or `ANTHROPIC_API_KEY`) through `ClaudeAgentOptions.env`. `~/.claude` credentials are not read. An API key path was not tested (no key available).
- Model `claude-haiku-5-5` confirmed in `model_usage`. Ping round trip: 2.8 s wall (1.0 s API), 2 in / 4 out tokens, $0.00012.
- Structured output (`output_format` json_schema): "बीस हज़ार ..." -> `{"amount_inr": 20000}` in 3.6 s, 2 turns.
- Custom in-process MCP tool (`mcp__sarthi__press_digit`) was called with `{"digit":"3"}`. 4.8-6.6 s for a 2-tool-call turn, ~$0.0005.
- Permission denial: with `tools=[]` + `disallowed_tools` + `can_use_tool`, when the model tried `Bash` the CLI returned `No such tool available: Bash` (is_error). So built-ins are removed at the CLI level; `can_use_tool` is a second layer (the SDK warns it is shadowed for allowed `mcp__sarthi__*` tools, which is expected). The model attempted Bash in 2 of 4 runs.
- Live end-to-end (opt-in `pytest -m live`): ClaudeExtractor + ClaudeNavigator registered both scenarios (UPI and electricity) on the `reordered` variant; 2 passed in 38.6 s total. A first run failed because the system prompt lacked the approved field *values* (model handed off); fixed. `chaos` and `nested` were not exercised live.

## ElevenLabs (free tier, 10,000 credits)
- Premade voices usable on free tier via `GET /v1/voices` (21 listed). Defaults: sarthi=Sarah `EXAVITQu4vr4xnSDxMaL`, ivr=Matilda `XrExE9yKIg1WjnnlVkGX`, rep=Daniel `onwK4e9ZLuTAKqWW03F9`.
- Docs list STT `scribe_v1`, `scribe_v2`, `scribe_v3`; TTS `eleven_flash_v2_5`, `eleven_multilingual_v2`, `eleven_v3`. Used: `scribe_v2`, `eleven_flash_v2_5`.
- TTS spend: **41 characters** (Hindi "नमस्ते, मैं सारथी हूँ।" 22 chars, 1.9 s incl. cold start; English "Hello, I am Sarthi." 19 chars, 0.5 s). The provider's subscription endpoint then showed 19 of 10,000 used (flash models appear to bill 0.5 credit/char, or it lags), so our char ledger is conservative.
- STT round trip on that generated mp3 (**simulated audio can be transcribed**): Hindi -> "नमस्ते, मैं सारथी हूँ।" (exact), English -> "Hello, I am Sarthi" (exact, no period). 0.5 s each.
- Not tested: STT on real microphone webm/ogg, STT >60 s rejection (we check wav headers and Scribe word timestamps), 429/quota behaviour (unit-tested with mocks only).

## Rules research (see `app/rules/registry.yaml`)
- RBI circular RBI/2019-20/67 (DPSS.CO.PD No.629/02.01.014/2019-20, 20 Sep 2019, effective 15 Oct 2019), read on rbi.org.in: UPI beneficiary not credited -> auto-reversal T+1, Rs 100/day; payment to merchant debited but unconfirmed -> T+5, Rs 100/day. **verified**. Whether "days" means working days was not confirmed; the engine skips weekends only and says so.
- RBI Integrated Ombudsman: RB-IOS 2026 (issued 16 Jan 2026, in force 1 Jul 2026) replaces the 2021 scheme; 30-day wait, 90-day filing window, cms.rbi.org.in, 14448 (from lead's research / RBI FAQ). Scheme PDF itself not read by me.
- Electricity (Rights of Consumers) Rules 2020 and UP CGRF/Ombudsman timelines: **needs_verification**. Sources conflict (45/60/90 days for CGRF; 30 days Ombudsman appeal); the 45-day figure in the registry is a flagged placeholder.

## Known gaps
- Docker image 2.2 GB (bundled CLI). Voice approval is advisory only by design. Business-day calendar has no holidays.
- No STT/TTS live test through the HTTP API (service layer tested with mocked HTTP; the same VoiceService class ran live in the spike script).
