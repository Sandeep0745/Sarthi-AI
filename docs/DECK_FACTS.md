# DECK_FACTS — the only real-world numbers allowed on slides / in narration

Source IDs refer to `docs/research/SOURCES.md` (checked 2026-11-28). Re-check anything older than 30 days before final render.
Rule: if a number isn't in the "Use" table, it doesn't go on a slide. Illustrative persona (Rameshwar ji, 68) must be labelled "Illustrative".

## Use (verified / verified-secondary)

| # | Slide use | Exact wording to use | Source | Caveat to keep in notes |
|---|---|---|---|---|
| F1 | Problem / rules | "RBI rule since Oct 2019: a failed UPI payment to a merchant must auto-reverse within T+5 days; after that, ₹100 per day compensation." | S01 | Rule exists ≠ citizens receive it; we do not claim non-compliance rates. |
| F2 | Rules | "Failed UPI transfer to a person: T+1 reversal, then ₹100/day." | S01 | — |
| F3 | Escalation | "If the bank doesn't reply in 30 days, or the reply is unsatisfactory, a citizen can go to the RBI Ombudsman (cms.rbi.org.in) — within 90 days." | S02, S03 | Cite **RB-IOS 2026** (in force 1 Jul 2026), not 2021. |
| F4 | Scale | "UPI: 24.5 billion transactions in Aug 2026" or "~218.6 billion in FY26". | S20 | Volume, not failures. Never multiply by an assumed failure rate on a slide without labelling it an assumption. |
| F5 | Scale | "RBI Ombudsman received 13.3 lakh complaints in FY25 (+13.6%)." | S21 | All regulated entities, all categories — not UPI only. |
| F6 | Scale (electricity) | "UP's 1912 power helpline logged ~95 lakh complaints in FY26, incl. ~8.9 lakh bill-revision requests (as reported)." | S11 | Official claims quoted by press; resolution % is self-reported — avoid quoting 99%. |
| F7 | Who | "India had ~138 million people aged 60+ in 2021; projected ~194 million by 2031." | S22 | Projections. |
| F8 | Who | "Among Indians 45+, three in five women and one in three men never attended school (LASI 2017-18)." | S23 | Supports voice-first; not a digital-literacy stat. |
| F9 | Language | "Hindi is the mother tongue of 43.6% of Indians (Census 2011); 22 Scheduled languages." | S24 | 2011 data. |
| F10 | GTM | "5.67 lakh Common Services Centres, 4.41 lakh at Gram Panchayat level (Oct 2025)." | S25 | Partnership is **proposed** only. |
| F11 | Why now | "Wispr Flow: India is its fastest-growing market; launched Hinglish voice model (TechCrunch, May 2026)." | S40 | Company claims. |
| F12 | Competition | "Google's 'Call for Me' (US-only preview, Sep 2026) waits on hold and navigates menus for users — proof the citizen-side pattern is real; not available in India or Indian languages." | S41 | Be fair: Google is far ahead on telephony. |
| F13 | Competition | "Indian voice-AI leaders (Exotel, Sarvam, Bolna, Karta) sell to institutions. Sarthi sits on the citizen's side." | S42 | Don't claim "no one does this". |

## Do NOT use (unverified / not found)
- Any "% of Indians frustrated by IVR" figure (no India survey found, S30/S31).
- UP CGRF / Ombudsman day counts (S10 conflicts).
- RB-IOS 2026 compensation caps (S04) unless scheme PDF is read and status upgraded.
- NPCI helpline number (S07).
- UPI failure/decline rates — not researched; if needed, source from NPCI technical decline data and add to SOURCES first.
- Any claim of money recovered, real calls placed, partnerships, users or traction.

## Product facts the deck must state accurately
- Helplines are **simulated**: "Sahyog Bank (Simulated)", "Gorakh Vidyut Seva (Simulated)". Reference IDs are simulated.
- Runtime model: Claude via Claude Agent SDK (`claude-haiku-5-5`, configurable). Voice: ElevenLabs (free tier, budget-capped; attribution required — S50).
- Registration ≠ resolution ≠ money recovered.


## Project measurements (our own runs, not external facts)
| # | Use | Exact wording | Source file | Caveat |
|---|---|---|---|---|
| M1 | Cost | "Model-navigation cost: $0.0308 for 16 live matrix runs (about $0.002 per call), Claude Haiku 5.5." | `eval/results/20261128T125110Z_navmatrix_live_ai_haiku.json` | Navigation only. **Total cost per completed case is not measured**: never present M1 as it. |
| M2 | Navigation | "Same menus and seeds: adaptive 24/24, fixed script 8/24 (rerun 29 Nov matches)." | `eval/results/20261129T160952Z_navmatrix_keyless_phase3.json` | Simulated helplines. |
| M3 | Shield | "Held-out set: 17/18 scam lines caught on first scoring, 0/16 false alarms." | `eval/results/20261129T161445Z_shield_heldout_before_fixes.json` | Synthetic text, simulator only. |
