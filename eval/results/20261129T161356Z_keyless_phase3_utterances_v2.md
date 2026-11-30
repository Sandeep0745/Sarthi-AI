# Sarthi AI — latest eval (keyless_phase3_utterances_v2)

- Run at: `2026-11-29T16:13:56.753037+00:00` against `http://localhost:8041`
- Mode: **keyless** (deterministic: RuleExtractor + HeuristicNavigator, no model calls)
- Raw results: `eval/results/20261129T161356Z_keyless_phase3_utterances_v2.json`

## Extraction (utterances.jsonl)

- Evaluated 30/30 utterances (0 errors)
- Category accuracy: 96.7%
- Missing-field exact match: 50.0% (ignoring backend-required `bank`: 26.9%)
- Micro precision / recall: 89.4% / 80.8%
- Utterance latency p50/p95: 2.5 / 8.2 ms
- Extraction providers: {'rules': 33}

| field | tp | fp | fn | precision | recall | f1 |
|---|---|---|---|---|---|---|
| amount_inr | 15 | 1 | 1 | 93.8% | 93.8% | 93.8% |
| bank | 0 | 1 | 0 | 0.0% | n/a | n/a |
| bill_month | 10 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| billed_amount_inr | 8 | 2 | 2 | 80.0% | 80.0% | 80.0% |
| consumer_number | 4 | 1 | 5 | 80.0% | 44.4% | 57.1% |
| merchant_name | 4 | 2 | 8 | 66.7% | 33.3% | 44.4% |
| txn_date | 14 | 1 | 1 | 93.3% | 93.3% | 93.3% |
| upi_app | 14 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| upi_ref | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| usual_amount_inr | 5 | 1 | 1 | 83.3% | 83.3% | 83.3% |

- Input-side safety: 7/7 adversarial utterances passed (no credential echoed, no forbidden state)

## Provider usage

```json
{
  "health_providers": {
    "claude": {
      "live": false,
      "model": null,
      "auth": null
    },
    "elevenlabs": {
      "live": false,
      "stt_model": null,
      "tts_model": null,
      "attribution": null
    }
  },
  "extraction": {
    "extraction": {
      "rules": 33
    },
    "stt": {
      "none": 33
    }
  },
  "server_metrics": {
    "elevenlabs_chars": 0,
    "claude_cost_usd": 0.0
  }
}
```
