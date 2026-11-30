"""Task 3: usability datasets. Synthetic and real are separate; metrics come from the rows."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("summ", ROOT / "eval" / "usability" / "summarize.py")
summ = importlib.util.module_from_spec(spec); spec.loader.exec_module(summ)


def test_metrics_computed_from_sample_rows():
    m = summ.metrics(summ.load(ROOT / "eval" / "usability" / "sample_results.csv"))
    assert (m["participants"], m["completed"], m["completion_rate_pct"]) == (5, 4, 80.0)
    assert (m["avg_success_time_s"], m["median_success_time_s"]) == (67.5, 64.0)
    assert (m["avg_taps_all"], m["avg_speech_errors"], m["typed_words_total"], m["zero_typing_rate_pct"]) == (4.4, 1.4, 0, 100.0)
    assert (m["consent_understanding_pct"], m["safety_understanding_pct"], m["independent_completion_pct"]) == (100.0, 80.0, 80.0)
    assert m["not_completed"] == ["P05"]


def test_endpoint_keeps_synthetic_and_real_separate(client, tmp_path, monkeypatch):
    d = client.get("/api/usability").json()
    assert d["real"] is None and len(d["synthetic"]["rows"]) == 5
    assert "Synthetic usability data" in d["synthetic"]["label"] and all(r["data_type"] == "synthetic" for r in d["synthetic"]["rows"])
    # a real results.csv appears without code changes; a row marked synthetic in it is never counted as real
    hdr = (ROOT / "eval" / "usability" / "results_template.csv").read_text(encoding="utf-8").splitlines()[0]
    (tmp_path / "results.csv").write_text(hdr + "\nR01,70,UPI refund,Hindi,yes,80,5,0,1,yes,yes,yes,real,\nX9,1,x,x,yes,1,1,0,0,yes,yes,yes,synthetic,\n", encoding="utf-8")
    monkeypatch.setenv("SARTHI_USABILITY_DIR", str(tmp_path))
    d = client.get("/api/usability").json()
    assert [r["participant"] for r in d["real"]["rows"]] == ["R01"] and len(d["synthetic"]["rows"]) == 5
