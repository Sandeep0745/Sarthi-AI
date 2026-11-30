# Who can see a case (owner scoping)

Sarthi has no login. Each browser profile creates a random **owner token** on first use (`localStorage.sarthi_owner`) and sends it
as the `X-Sarthi-Owner` header on every API call. Where a browser cannot add a header (the event stream, receipt links, `<audio>`),
it is sent as `?owner=`. The token identifies a browser profile, not a person, and contains no personal data.

- Sessions, utterances, consent, language changes, calls, events, hand-off, complaints, receipts, escalation drafts, status
  queries and generated audio are all checked against the owner. Another owner's id gets **404**, exactly like an unknown id.
- **Duplicate detection is per owner**: the same profile filing the same complaint again is told it is already registered and
  no second call is made; a different profile with an identical-looking transaction gets its own case.
- Requests with no token (scripts, tests) share the owner `anonymous-default`.
- **Existing local data**: databases created before this change get an `owner` column on startup and their rows are assigned to
  `legacy-local-data`. They stay on disk and are hidden from normal browsers. To view them, set
  `localStorage.sarthi_owner = "legacy-local-data"` in the browser console on your own machine.
- Clearing site data creates a new token, and the old cases are then no longer reachable from that browser. This is the trade-off of
  having no accounts. The tracker says so.
- ElevenLabs budget: characters are **reserved atomically** before a provider call and released if it fails, so concurrent requests
  cannot overspend; identical concurrent texts are generated once.

Tests: `backend/tests/test_ownership.py`; real-browser `TWO PROFILES` test in `frontend/e2e/real-backend.spec.ts`.
