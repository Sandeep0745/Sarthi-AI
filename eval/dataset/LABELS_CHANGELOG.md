# Extraction label versions

## v2 (2026-11-29) — `utterances_v2.jsonl`
- `bank` added to `expected_missing` for the 17 UPI items that do not state the citizen's bank: u01, u02, u03, u04, u05, u06, u07, u08, u09, u10, u11, u12, u21, u23, u25, u26, u29.
- Why: a failed-UPI dispute is raised with the citizen's own (remitter) bank, so the backend requires `bank`
  (`backend/app/extraction/rules.py`, `REQUIRED`) and asks for it. v1 gold did not, so every such item scored as a
  missing-field mismatch even when the system behaved as designed. This was the known "bank required-field disagreement".
- No utterance text, category or field value changed.

## v1 — `utterances.jsonl`
Original labels. Kept unchanged so archived results (`eval/results/2026112*`) stay reproducible.
