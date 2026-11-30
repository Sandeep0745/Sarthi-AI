# Small paired usability test: manual helpline vs Sarthi

**Purpose:** measure whether people complete the same fictional complaint with less effort and fewer errors using Sarthi, and whether
they understand what they agreed to share. **No result is reported until real sessions are run.** Report n and every failure.

**Participants:** 6–10 adults, ideally including two aged 55+ and two who prefer Hindi. Collect only a pseudonym (P01…),
an age band and the language they prefer. Get verbal consent first. Record no names, phone numbers or real account data.

**Tasks.** Each person does both. The order alternates by participant number (odd: A then B; even: B then A):
- **A. Manual:** use the simulated IVR text menu in `/control` (Variant: reordered) to register the fictional complaint by choosing
  options and typing the answers yourself.
- **B. Sarthi:** on `/file` (phone, Chrome), report the same fictional complaint by voice and get it registered.

**Fictional case card** (handed over on paper): "Yesterday ₹2,000 left your Sahyog Bank account by PhonePe for Sharma Kirana Store,
but the shop did not get it. UPI ref 4xxxxxxxxx12."

**Measure for each task:** completed without help (yes/no), help requests (count), time to reference (s), taps and keystrokes
(observer tally or screen recording), errors (wrong amount or date submitted, wrong menu option, gave up), and for B only, consent
comprehension: right after approving, ask "Which details did you allow Sarthi to share, and with whom?" Score 2 = all correct,
1 = partly, 0 = wrong.

**Record (Sarthi task):** copy `eval/usability/results_template.csv` to `eval/usability/results.csv` and add one row per real
participant: `participant, age, complaint, language, completed, time_s, taps, typed_words, speech_errors, understood_consent,
understood_safety, independent_completion, data_type=real, notes`. Write the observed cause of any failure in `notes`.
Then run `python eval/usability/summarize.py` (writes `eval/usability/summary.json`). The Judge Control Room reads
`results.csv` directly (Docker mounts `eval/usability/` read-only), so real rows appear there **without code changes**,
in their own "Real participant results" section. Record the manual-IVR task (A) times and errors in the notes or a separate
sheet until a paired view is added. Never round away a failure. Quote real numbers, with "n = X", only if X ≥ 5; otherwise
call it a pilot.

## Synthetic demonstration data (not evidence)
`eval/usability/sample_results.csv` holds five **illustrative, synthetic** rows (P01–P05) used only to demonstrate the
Judge Control Room dashboard. They are not real people and not results of any test. The dashboard labels them
**"Synthetic usability data — demonstration only. Real participant validation pending."** and never mixes them with real
rows (rows marked `data_type=synthetic` are never counted as real). Computed from those rows: completion 80% (4/5), average
successful time 67.5 s, median 64 s, average taps 4.4, average speech errors 1.4, typed words 0 (zero-typing 100%), consent
understanding 100%, safety understanding 80%, independent completion 80%. P05 did not complete; the dataset records no
cause, so none is stated.

**Real participant testing status: pending (0 participants).**
