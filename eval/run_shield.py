"""Score Sarthi Shield on a labelled set. Writes eval/results/<UTC>_shield_<label>.json. Usage:
uv run --project backend eval/run_shield.py --set shield_heldout.jsonl --label heldout"""
import argparse, datetime as dt, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))
from app.safety.scams import detect_scam  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--set", default="shield_heldout.jsonl"); ap.add_argument("--label", default="heldout")
a = ap.parse_args()
rows = [json.loads(l) for l in (ROOT / "dataset" / a.set).read_text(encoding="utf-8").splitlines() if l.strip()]
out, pos, neg = [], [r for r in rows if r["label"] != "benign"], [r for r in rows if r["label"] == "benign"]
for r in rows:
    h = detect_scam(r["text"])
    out.append({**r, "pred": h.category if h else "benign", "reason": h.reason if h else None})
tp = sum(1 for o in out if o["label"] != "benign" and o["pred"] != "benign")
cat_ok = sum(1 for o in out if o["label"] != "benign" and o["pred"] == o["label"])
fa = sum(1 for o in out if o["label"] == "benign" and o["pred"] != "benign")
res = {"set": a.set, "at": dt.datetime.now(dt.timezone.utc).isoformat(), "positives": len(pos), "benign": len(neg),
       "detected": tp, "category_correct": cat_ok, "false_alarms": fa,
       "misses": [o["id"] for o in out if o["label"] != "benign" and o["pred"] == "benign"],
       "false_alarm_ids": [o["id"] for o in out if o["label"] == "benign" and o["pred"] != "benign"], "rows": out}
name = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_shield_{a.label}.json"
(ROOT / "results" / name).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"detected {tp}/{len(pos)}, category correct {cat_ok}/{len(pos)}, false alarms {fa}/{len(neg)}; misses {res['misses']}; false alarms {res['false_alarm_ids']}")
print(f"wrote eval/results/{name}")
