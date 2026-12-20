import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.jurisdictions.nsw import runs  # noqa: E402


def test_fingerprint_is_stable_and_leaves_out_outputs():
    files = runs.input_files(ROOT)
    assert "data/nsw/polls/nsw_2027_polls.csv" in files
    assert "model/src/elections_engine/jurisdictions/nsw/forecast.py" in files
    assert not [f for f in files if f.startswith(runs.RUN_DIR + "/")]
    assert runs.inputs_sha256(ROOT) == runs.inputs_sha256(ROOT)


def test_history_is_rebuilt_from_dated_runs():
    page = json.loads((ROOT / "app/nsw/2027/history.generated.json").read_text())
    assert page == runs.history(ROOT)
    assert [r["cutoff"] for r in page] == sorted(r["cutoff"] for r in page)


def test_page_shows_the_latest_run_or_the_frozen_one():
    page = (ROOT / "app/nsw/2027/forecast.generated.json").read_text()
    if runs.frozen(ROOT):
        assert page == (ROOT / runs.FINAL_DIR / "forecast.json").read_text()
    else:
        latest = sorted((ROOT / runs.RUN_DIR).glob("????-??-??.json"))[-1]
        assert page == latest.read_text()


def test_frozen_run_matches_its_manifest():
    if not runs.frozen(ROOT):
        pytest.skip("no frozen final run yet")
    assert runs.verify_freeze(ROOT) == []


def test_freeze_refuses_a_late_cutoff(tmp_path):
    with pytest.raises(SystemExit):
        runs.write_freeze(tmp_path, {"cutoff": "2027-03-13"}, "{}")


def _run(cutoff, polls_used, latest, alp, alp_maj, sha):
    fam = ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"]
    vote = dict(zip(fam, [alp, 24.0, 23.0, 14.0, 9.0]))
    return {"cutoff": cutoff, "polls_used": polls_used, "latest_poll": latest, "sims": 2000, "inputs_sha256": sha,
            "statewide_pct": {f: {"centre": v} for f, v in vote.items()},
            "seats_by_family": {f: {"mean": 10.0} for f in fam},
            "probabilities": {"alp_majority": alp_maj, "no_majority": 1 - alp_maj, "coalition_majority": 0.001}}


def test_change_summary_lists_new_polls_and_moves():
    polls = pd.DataFrame({"date": pd.to_datetime(["2026-11-11", "2026-10-01", "2026-12-30"]),
                          "pollster": ["DemosAU", "Resolve", "Redbridge"],
                          "ALP": [30.0, 29, 32], "LIB_NAT": [24.0, 23, 23], "ONP": [22.0, 26, 22], "GRN": [15.0, 13, 14],
                          "OTH_IND": [9.0, 9, 9]})
    s = runs.change_summary(_run("2026-12-19", 1, "2026-11-11", 30.0, 0.43, "a"),
                            _run("2027-01-04", 3, "2026-12-30", 31.0, 0.51, "b"), polls)
    assert "2026-12-30 Redbridge" in s and "1 added with fieldwork ending on or before 2026-11-11" in s
    assert "31.0 (+1.0)" in s and "Labor majority 51% (was 43%)" in s and "Coalition majority <1%" in s
