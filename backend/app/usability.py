"""Usability datasets for the Judge Control Room. Synthetic demonstration rows and real participant rows are always
returned separately and never merged. Metrics are computed by the dashboard from these rows (and by
eval/usability/summarize.py with the same formulas)."""
from __future__ import annotations

import csv
import os
from pathlib import Path

SYNTH_LABEL = "Synthetic usability data — demonstration only. Real participant validation pending."
FIELDS = ["participant", "age", "complaint", "language", "completed", "time_s", "taps", "typed_words", "speech_errors",
          "understood_consent", "understood_safety", "independent_completion", "data_type", "notes"]


def _dirs() -> list[Path]:
    out = []
    if os.environ.get("SARTHI_USABILITY_DIR"):
        out.append(Path(os.environ["SARTHI_USABILITY_DIR"]))
    out.append(Path(__file__).resolve().parents[2] / "eval" / "usability")   # repository checkout
    out.append(Path(__file__).resolve().parent / "data" / "usability")        # bundled copy (Docker image)
    return out


def _read(name: str) -> tuple[list[dict], str | None]:
    for d in _dirs():
        p = d / name
        if p.exists():
            rows = [{k: (r.get(k) or "").strip() for k in FIELDS} for r in csv.DictReader(p.open(encoding="utf-8"))]
            rows = [r for r in rows if r["participant"] and "delete this example row" not in r["notes"]]
            return rows, p.name
    return [], None


def datasets() -> dict:
    synth, s_src = _read("sample_results.csv")
    real, r_src = _read("results.csv")
    real = [r for r in real if r["data_type"].lower() != "synthetic"]   # a synthetic row never counts as real
    return {"synthetic": {"label": SYNTH_LABEL, "source": s_src, "rows": synth},
            "real": {"label": "Real participant results", "source": r_src, "rows": real} if real else None}
