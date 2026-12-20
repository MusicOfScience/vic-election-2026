import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.jurisdictions.nsw import backtest as B  # noqa: E402


def test_2019_polls_stop_before_polling_day_and_fold_one_nation():
    p = B.load_polls(ROOT, 2019)
    assert len(p) == 30 and p.date.max() < np.datetime64("2019-03-23")
    assert list(p.columns[-4:]) == list(B.FAMILIES_4)
    assert np.allclose(p.loc[:, list(B.FAMILIES_4)].sum(axis=1), 100)
    assert set(p.pollster) == {"Newspoll", "Galaxy", "ReachTEL", "Essential", "Roy Morgan"}


def test_2019_fold_uses_only_earlier_information():
    cyc = B.load_fold(ROOT, 2019)
    d = cyc.districts.set_index("district_id")
    assert len(d) == 93 and np.allclose(d.loc[:, list(cyc.families)].sum(axis=1), 1)
    assert d.loc["orange", "incumbent"] == "OTH_IND" and d.loc["wagga-wagga", "incumbent"] == "OTH_IND"
    # by-election prior and field where the new member had not stood in 2015
    assert "McGIRR Joe" in set(cyc.ballot[cyc.ballot.district_id == "wagga-wagga"].candidate)
    assert d.loc["orange", "OTH_IND"] > 0.3
    cfg = B.config(ROOT, 2019)
    assert B.VIC_SPATIAL[2019].endswith("2022.json")       # leave-2022-out = VIC 2010, 2014, 2018
    assert "NSW2019" in B.PERSONAL_VOTE_EXCLUDE[2019] and "VIC2022" in B.PERSONAL_VOTE_EXCLUDE[2019]
    assert set(cfg["poll"]["error_sd"]) == set(B.FAMILIES_4)


def test_committed_2019_fold_is_complete():
    r = json.loads((ROOT / "data/nsw/backtests/forecast_2019.json").read_text())
    assert r["count_train_years"] == [2015] and r["polls_used"] == 30
    for s in ("as_was", "statewide_actual"):
        v = r["settings"][s]
        assert sum(v["seats_actual"].values()) == 93
        assert 0 < v["winner_accuracy"] <= 1 and 0 < v["favourite_mean_prob"] <= 1


def test_notional_2019_results_balance_and_cover_the_2023_districts():
    import pandas as pd
    n = pd.read_csv(ROOT / "data/nsw/history/notional_2019_on_2021_boundaries.csv")
    t = pd.read_csv(ROOT / "data/nsw/history/2023/la_turnout.csv")
    assert set(n.slug) == set(t.slug)
    g = n.groupby("slug")
    assert (g.first_preference_votes.sum() == g.formal_votes.first()).all()
    B.notional(ROOT)   # every party label maps to a group


def test_2023_fold_uses_the_notional_base_and_bega():
    cyc = B.load_fold(ROOT, 2023)
    d = cyc.districts.set_index("district_id")
    assert len(d) == 93 and np.allclose(d.loc[:, list(cyc.families)].sum(axis=1), 1)
    assert d.loc["bega", "incumbent"] == "ALP" and "HOLLAND Michael" in set(cyc.ballot[cyc.ballot.district_id == "bega"].candidate)
    assert d.loc["sydney", "incumbent"] == "OTH_IND" and d.loc["upper-hunter", "incumbent"] == "LIB_NAT"
    assert B.load_polls(ROOT, 2023).date.max() < np.datetime64("2023-03-25")
    r = json.loads((ROOT / "data/nsw/backtests/forecast_2023.json").read_text())
    assert r["count_train_years"] == [2015, 2019]
    assert sum(r["settings"]["as_was"]["seats_actual"].values()) == 93
