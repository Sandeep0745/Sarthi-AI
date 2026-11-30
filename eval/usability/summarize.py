"""Compute usability metrics from CSV rows. Synthetic (sample_results.csv) and real (results.csv) are kept separate.
Writes eval/usability/summary.json and the bundled copy the backend serves (backend/app/data/usability/).
The same formulas are used by the Judge Control Room (frontend computes them from the rows it receives)."""
import csv, json, shutil, statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLE = HERE.parents[1] / "backend" / "app" / "data" / "usability"
YES = {"yes", "y", "true", "1"}


def load(p: Path) -> list[dict]:
    if not p.exists():
        return []
    rows = [r for r in csv.DictReader(p.open(encoding="utf-8")) if (r.get("participant") or "").strip()]
    return [r for r in rows if "delete this example row" not in (r.get("notes") or "")]


def metrics(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    yes = lambda r, k: (r.get(k) or "").strip().lower() in YES
    num = lambda r, k: float(r.get(k) or 0)
    n = len(rows); ok = [r for r in rows if yes(r, "completed")]
    t_ok = [num(r, "time_s") for r in ok]
    pct = lambda k: round(100 * sum(yes(r, k) for r in rows) / n, 1)
    return {
        "participants": n, "completed": len(ok), "completion_rate_pct": round(100 * len(ok) / n, 1),
        "avg_success_time_s": round(statistics.mean(t_ok), 1) if t_ok else None,
        "median_success_time_s": round(statistics.median(t_ok), 1) if t_ok else None,
        "avg_taps_all": round(statistics.mean(num(r, "taps") for r in rows), 2),
        "avg_speech_errors": round(statistics.mean(num(r, "speech_errors") for r in rows), 2),
        "typed_words_total": int(sum(num(r, "typed_words") for r in rows)),
        "zero_typing_rate_pct": round(100 * sum(num(r, "typed_words") == 0 for r in rows) / n, 1),
        "consent_understanding_pct": pct("understood_consent"), "safety_understanding_pct": pct("understood_safety"),
        "independent_completion_pct": pct("independent_completion"),
        "not_completed": [r["participant"] for r in rows if not yes(r, "completed")],
    }


def main():
    synth, real = load(HERE / "sample_results.csv"), load(HERE / "results.csv")
    out = {"synthetic": {"label": "Synthetic usability data — demonstration only. Real participant validation pending.",
                         "metrics": metrics(synth)},
           "real": {"label": "Real participant results", "metrics": metrics(real)} if real else None}
    (HERE / "summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    BUNDLE.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "sample_results.csv", BUNDLE / "sample_results.csv")
    if (HERE / "results.csv").exists():
        shutil.copyfile(HERE / "results.csv", BUNDLE / "results.csv")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
