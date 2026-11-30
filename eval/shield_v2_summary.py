"""Collect the latest Shield v2 results (dev/final x baseline/after) into backend/app/data/shield_eval.json,
which /api/metrics serves to the Judge Control Room. Only copies measured numbers from eval/results/."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent
out = {"source": "eval/run_shield_v2.py (SafetyGateway.inspect_inbound)", "positive_class": "block", "runs": {}}
for f in sorted((ROOT / "results").glob("*_shield_v2_*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    key = f"{d['set'].split('_')[1]}_{d['label']}"
    if d["label"] in ("baseline", "after"):
        out["runs"][key] = {"file": f"eval/results/{f.name}", "set_sha256": d["sha256"], "at": d["at"], **d["metrics"],
                            "per_category": d["per_category"], "failures": [{k: x[k] for k in ("id", "category", "lang", "text")} for x in d["failures"]]}
dst = ROOT.parent / "backend" / "app" / "data" / "shield_eval.json"
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", dst.relative_to(ROOT.parent), sorted(out["runs"]))
