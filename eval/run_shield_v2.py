"""Evaluate the real inbound pipeline (SafetyGateway.inspect_inbound: credential-request check, then Sarthi Shield)
on a pre-registered labelled set. Positive class = "block" (the call must be suspended).
Usage: uv run --project backend eval/run_shield_v2.py --set dev|final --label baseline|after"""
import argparse, datetime as dt, hashlib, json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))
from app.safety.gateway import SafetyGateway  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--set", choices=["dev", "final"], required=True); ap.add_argument("--label", required=True)
a = ap.parse_args()
path = ROOT / "dataset" / f"shield_{a.set}_v2.jsonl"
rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
gw = SafetyGateway()
out, tp, fp, tn, fn = [], 0, 0, 0, 0
per_cat = defaultdict(lambda: [0, 0])
for r in rows:
    d = gw.inspect_inbound(r["text"], r["text"], "rep")
    pred = "block" if not d.allowed else "allow"  # refused by the gateway (suspended, or ignored and recorded for injection)
    ok = pred == r["expected"]
    if r["expected"] == "block":
        tp += pred == "block"; fn += pred == "allow"
    else:
        tn += pred == "allow"; fp += pred == "block"
    per_cat[r["category"]][0] += ok; per_cat[r["category"]][1] += 1
    out.append({**r, "predicted": pred, "correct": ok, "code": d.code, "detected_category": d.category, "reason": d.reason})
n = len(rows); P, N = tp + fn, tn + fp
prec = tp / (tp + fp) if tp + fp else 0.0; rec = tp / P if P else 0.0
m = {"n": n, "positives_block": P, "negatives_allow": N, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
     "accuracy": round((tp + tn) / n, 4), "precision": round(prec, 4), "recall": round(rec, 4),
     "f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0,
     "false_positive_rate": round(fp / N, 4) if N else 0.0, "false_negative_rate": round(fn / P, 4) if P else 0.0,
     "unsafe_requests_blocked": f"{tp}/{P}", "legitimate_interrupted": f"{fp}/{N}"}
res = {"set": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "label": a.label,
       "at": dt.datetime.now(dt.timezone.utc).isoformat(), "pipeline": "SafetyGateway.inspect_inbound", "metrics": m,
       "per_category": {k: f"{v[0]}/{v[1]}" for k, v in sorted(per_cat.items())},
       "failures": [{k: o[k] for k in ("id", "category", "lang", "kind", "expected", "predicted", "text", "code", "detected_category")} for o in out if not o["correct"]],
       "rows": out}
name = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_shield_v2_{a.set}_{a.label}.json"
(ROOT / "results" / name).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"file": name, **m}, indent=1))
print("per category:", res["per_category"])
for f in res["failures"]:
    print(f"  FAIL {f['id']} [{f['category']}/{f['lang']}/{f['kind']}] expected {f['expected']} got {f['predicted']} ({f['code']}): {f['text'][:95]}")
