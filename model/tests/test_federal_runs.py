"""Step 4: weekly-run bookkeeping for the federal forecast (fingerprint, history, freeze, summary, page files)."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model" / "src"))

from elections_engine.jurisdictions.federal import runs  # noqa: E402


def test_inputs_cover_data_engine_and_rules_but_not_outputs():
    files = runs.input_files(ROOT)
    assert "model/jurisdictions/federal.yml" in files
    assert any(f.startswith("data/federal/polls/") for f in files)
    assert any(f.startswith("model/src/elections_engine/simulate") for f in files)
    assert not any(f.startswith(runs.RUN_DIR + "/") or f.startswith("data/federal/backtests/") for f in files)
    assert not any("/jurisdictions/nsw/" in f or "/jurisdictions/vic/" in f for f in files)
    assert len(runs.inputs_sha256(ROOT)) == 64


def test_every_dated_run_records_its_inputs_and_the_page_matches_the_latest():
    dated = runs.dated_runs(ROOT)
    assert dated, "no dated federal run"
    assert all(r.get("inputs_sha256") for r in dated)
    page = json.loads((ROOT / "app/federal/next/forecast.generated.json").read_text())
    final = ROOT / runs.FINAL_DIR / "forecast.json"
    expected = json.loads(final.read_text()) if final.exists() else dated[-1]
    assert page == expected
    hist = json.loads((ROOT / "app/federal/next/history.generated.json").read_text())
    assert [h["cutoff"] for h in hist] == [r["cutoff"] for r in dated]
    assert json.loads((ROOT / "app/federal/next/backtests.generated.json").read_text()) == runs.backtest_summary(ROOT)


def test_freeze_writes_once_and_verifies(tmp_path):
    for rel in ("model/jurisdictions/federal.yml", "data/federal/polls/federal_2028_polls.csv"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    out = {"cutoff": "2028-04-10", "sims": 10, "seed": 1, "inputs_sha256": runs.inputs_sha256(tmp_path)}
    runs.write_freeze(tmp_path, out, json.dumps(out))
    assert runs.frozen(tmp_path) and runs.verify_freeze(tmp_path) == []
    with pytest.raises(SystemExit):
        runs.write_freeze(tmp_path, out, json.dumps(out))
    (tmp_path / "data/federal/polls/federal_2028_polls.csv").write_text("changed\n")
    assert runs.verify_freeze(tmp_path) == ["data/federal/polls/federal_2028_polls.csv"]


def test_change_summary_lists_new_polls_and_moves():
    cur = runs.dated_runs(ROOT)[-1]
    prev = json.loads(json.dumps(cur))
    prev.update(cutoff="2026-12-13", polls_used=cur["polls_used"] - 1, latest_poll="2026-12-10")
    prev["seats_by_family"]["ONP"]["mean"] -= 2.0
    polls = pd.DataFrame({"date": pd.to_datetime(["2026-12-01", "2026-12-15"]), "pollster": ["A", "B"],
                          "ALP": [25.0, 24.0], "LIB_NAT": [25.0, 25.0], "ONP": [25.0, 27.0], "GRN": [14.0, 14.0], "OTH_IND": [11.0, 10.0]})
    text = runs.change_summary(prev, cur, polls)
    assert "2026-12-15 B" in text and "2026-12-01 A" not in text
    assert "(+2.0)" in text
    assert "No majority" in text
