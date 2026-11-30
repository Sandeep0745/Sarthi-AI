# Built with Wispr Flow — evidence log

Wispr Flow is the team's **development dictation tool**. Sarthi the app does not call Wispr Flow and needs no Wispr key.
This file records where dictation was genuinely used to build the project. It is evidence, so:

- Log only real sessions, by the person who dictated. No reconstructed, "typical" or backfilled entries.
- Put screenshots and recordings in [`docs/evidence/wispr/`](evidence/wispr/README.md), named by activity ID.
- Never paste secrets, `.env` values or personal data into this file or the evidence folder.

**Current status (30 Nov 2026): no activity is verified.** The repository holds no Wispr Flow screenshot, recording or
history export yet. The owner has stated that Wispr Flow is their dictation tool for development; that statement is not, by
itself, evidence of a specific activity, so nothing below is marked complete.

## Verification states
| State | Meaning |
|---|---|
| Pending | Prompt prepared; not yet dictated, or dictated without evidence saved |
| Evidence attached | Screenshot/recording saved in `docs/evidence/wispr/`; dictated text pasted below |
| Verified | Reviewer checked that the dictated text matches the resulting change (commit hash or file diff recorded) |

## Evidence log
| ID | Development activity | Voice-dictated prompt (paste exactly as dictated) | Purpose | Resulting project improvement | Modified files | Screenshot / recording | Status |
|---|---|---|---|---|---|---|---|
| W01 | Natural complaint scenarios (Hindi, English, Hinglish) | _not yet dictated — use Prompt 1 below_ | Test extraction on phrasing the team did not write by keyboard | _pending_ | `eval/dataset/dictated_utterances.jsonl` (to be created) | _none yet_ | Pending |
| W02 | Unseen Sarthi Shield scam test cases | _not yet dictated — use Prompt 2 below_ | Held-out scam and benign lines from a human, not from the rule author | _pending_ | `eval/dataset/shield_dictated.jsonl` (to be created) | _none yet_ | Pending |
| W03 | Bug report and fix instruction | _not yet dictated — use Prompt 3 below_ | Report a real problem seen while using the app, by voice | _pending_ | _depends on the bug_ | _none yet_ | Pending |
| W04 | Accessibility testing scenarios | _not yet dictated — use Prompt 4 below_ | Scenarios for older, low-vision and low-literacy users | _pending_ | `docs/ACCESSIBILITY_SCENARIOS.md` (to be created) | _none yet_ | Pending |
| W05 | Documentation and demo narration | _not yet dictated — use Prompt 5 below_ | Final "Why Sarthi" wording in the team's own voice | _pending_ | `README.md` (VOICE-EDIT block), `deck/web/index.html` (dependencies slide) | _none yet_ | Pending |

When an activity is done: replace the italic placeholders with the exact dictated text, the commit hash, the changed files
and the evidence file names, then change the status. Add new rows (W06…) for any other genuine dictation.

## Five prompts to dictate into Claude Code with Wispr Flow
Speak them naturally; Hinglish is fine. Edit the bracketed parts with your own words *while dictating* — the point is that
the content comes from your voice, not from this file.

**Prompt 1 — complaint scenarios (W01)**
> "I'm going to dictate five complaint scenarios the way a real person would say them, in Hindi, Hinglish and English.
> [Dictate each one, for example: Kal mere papa ke account se teen hazaar rupaye Paytm se kat gaye, dukaan wale ko nahi mile…]
> Add them to a new file eval/dataset/dictated_utterances.jsonl with the category and fields I mention, keep the old datasets
> unchanged, run the keyless extractor on them, and tell me which fields it got wrong. Don't change the extractor yet."

**Prompt 2 — unseen scam cases (W02)**
> "These are new lines a fake helpline agent might say. Some are scams, some are normal. [Dictate at least ten, mixing
> Hindi, Hinglish and English, e.g. 'Sir, refund ke liye pehle ninety-nine rupaye ka verification charge bhejna padega' or
> 'Your complaint number has been generated, please note it.'] Put them in eval/dataset/shield_dictated.jsonl, label each
> one as scam or benign exactly as I said, run eval/run_shield.py on that file, and report detections and false alarms.
> Do not change the Shield rules to fit these lines."

**Prompt 3 — bug report (W03)**
> "Bug report. On [phone / browser], when I [what you did], I expected [what should happen] but I saw [what happened].
> It happens [always / sometimes]. Find the cause, fix it with the smallest change, add a test that fails before the fix,
> and run the backend and browser tests."

**Prompt 4 — accessibility scenarios (W04)**
> "Write accessibility test scenarios for Sarthi in a new file docs/ACCESSIBILITY_SCENARIOS.md. Cover an older user who
> speaks slowly with long pauses, someone with low vision using a large font and screen reader, someone who cannot read and
> relies only on Sarthi's voice, and someone on a noisy street. [Add any situation you have seen yourself.] For each one,
> give the steps, what Sarthi should do, and what would count as a failure."

**Prompt 5 — documentation and narration (W05)**
> "Replace the draft paragraph inside the VOICE-EDIT README block with this, word for word: [dictate your own 2–3 sentence
> 'Why Sarthi' paragraph]. Then put this one-paragraph summary in the VOICE-EDIT block on the deck dependencies slide:
> [dictate it], re-render the deck PDF, and check the slide still fits."

## How to capture the evidence (Windows)
1. Before dictating, start a recording: **Win + G → Capture → Record** (or OBS: Display Capture + microphone). Keep the
   Wispr Flow bar and the Claude Code window both visible.
2. Dictate the prompt with Wispr Flow into Claude Code. Do not retype or polish the text afterwards.
3. Stop the recording. Save it as `docs/evidence/wispr/W0N_session.mp4` (optional but strongest).
4. Open Wispr Flow's history, screenshot the entry (**Win + Shift + S**), crop out anything private, save as
   `docs/evidence/wispr/W0N_history.png`. Screenshot the prompt as it landed in Claude Code as `W0N_in_place.png`.
5. After Claude Code finishes, note the commit hash. Paste the exact dictated text, the hash and the changed files into the
   log row and set the status to **Evidence attached**.
6. The reviewer compares dictated text, diff and test output, then sets **Verified**.

## Where Wispr Flow appears in the submission
- README "Built with Wispr Flow" section: states the status above and links here.
- Demo video (`video/Sarthi_AI_walkthrough_2m55s.mp4`, 2:25–2:40): currently a statement card. It must be backed by at
  least one Verified entry above, or replaced by a genuine screen recording of a Wispr Flow session, before submission.

## Summary (fill when entries exist)
Verified entries: 0 · Evidence attached: 0 · Pending: 5 · Members who dictated: — · Most useful use: — · Honest limitations: —
