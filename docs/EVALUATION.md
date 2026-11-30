# Evaluation results index

Only numbers from files in `eval/results/` appear here. "Simulated" = the in-process helpline simulator; "synthetic text" =
lines written by the developer, not real calls or users. Historical results are kept; newer runs are listed separately.

## Measured (automated)
| Date | What | n | Result | Source |
|---|---|---|---|---|
| 28 Nov | Navigation, adaptive vs fixed script (historical) | 24 + 24 | 24/24 vs 8/24 | `eval/results/20261128T115353Z_navmatrix_keyless.json` |
| 29 Nov | Navigation rerun, same menus and seeds | 48 runs | 24/24 vs 8/24; changed menus 18/18 vs 2/18; 0 duplicate refs | `eval/results/20261129T160952Z_navmatrix_keyless_phase3.json` |
| 28 Nov | Live Claude navigator matrix | 16 runs | 16/16; SDK cost $0.0308 total | `eval/results/20261128T125110Z_navmatrix_live_ai_haiku.json` |
| 29 Nov | Keyless extraction, labels v2 | 30 utterances | category 96.7%; P/R 89.4% / 80.8%; missing-field exact 50.0% | `eval/results/20261129T163948Z_keyless_phase4_v2.json` |
| 29 Nov | Shield held-out v1 | 18 scam + 16 benign | first scoring 17/18, 0/16 false alarms | `eval/results/20261129T161445Z_shield_heldout_before_fixes.json` |
| 30 Nov | Shield v2, final set before changes | 26 unsafe + 18 legitimate | accuracy 70.5%, precision 93.3%, recall 53.8%, F1 68.3%, FPR 5.6% | `eval/results/*_shield_v2_final_baseline.json` |
| 30 Nov | Shield v2, final set after changes (untouched set, one run) | 26 unsafe + 18 legitimate | accuracy 95.5%, precision 100%, recall 92.3%, F1 96.0%, FPR 0%, FNR 7.7% | `eval/results/*_shield_v2_final_after.json` |
| 29 Nov | Test helpline across two processes | 1 run | dropped after registration; same reference recovered from its ledger | `eval/results/20261129T1653Z_testline_live.txt` |

Method notes: `docs/SHIELD_EVALUATION.md` (pre-registered sets, development vs final split), `eval/README.md` (harness).

## Synthetic demonstration data (not evidence)
| What | Where | Status |
|---|---|---|
| Usability dashboard rows P01–P05 | `eval/usability/sample_results.csv` → `/control` | illustrative only, labelled synthetic |

## Real participant / human testing
| What | Status |
|---|---|
| Usability sessions (`docs/USABILITY_TEST.md`) | pending, 0 participants |
| Real-phone voice check (`docs/PHONE_CHECK.md`) | pending |
| Fluent-speaker review, 10 regional languages (`docs/LANGUAGES.md`) | pending |
| Wispr Flow development evidence (`docs/built-with-wispr.md`) | pending, 0 verified |
