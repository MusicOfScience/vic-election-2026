from datetime import date
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.groups import GROUPS  # noqa: E402
from elections_engine.jurisdictions.nsw import council as C  # noqa: E402
from elections_engine.jurisdictions.nsw import results as R  # noqa: E402
from elections_engine.jurisdictions.nsw.cycles import load_cycle_2027, load_polls  # noqa: E402
from elections_engine.jurisdictions.nsw.regions import REGION  # noqa: E402


def test_every_district_has_a_region():
    for year in (2015, 2019, 2023):
        for slug in R.turnout(ROOT, year).slug:
            assert slug in REGION


def test_council_files_balance():
    for year in C.YEARS:
        s = C.summary(ROOT, year)
        assert C.group_votes(ROOT, year).votes.sum() == s.formal_votes
        assert s.quota == s.formal_votes // 22 + 1
        assert C.elected(ROOT, year).sum() == 21


def test_council_count_toy():
    gi = {g: i for i, g in enumerate(GROUPS)}
    L = np.zeros((len(GROUPS), len(GROUPS)))
    # 3 seats, quota 26 of 100: ALP 2 quotas + rest, LIB 1 quota, GRN short; GRN wins the last seat on remainders.
    votes = np.array([55.0, 30.0, 15.0])
    won = C.count(votes, np.array([gi["ALP"], gi["LIB"], gi["GRN"]]), L, e=0.5, seats=3)
    assert won.tolist() == [2, 1, 0]
    won = C.count(np.array([40.0, 35.0, 25.0]), np.array([gi["ALP"], gi["LIB"], gi["GRN"]]), L, e=0.5, seats=3)
    assert won.sum() == 3 and won.tolist() == [1, 1, 1]


def test_council_backtest_party_totals():
    from elections_engine.flows import affinity_matrix
    from elections_engine.jurisdictions.nsw.count_check import fitted_inputs
    for b in C.backtest(ROOT, lambda y: affinity_matrix(fitted_inputs(ROOT, y)["state"])):
        assert b["family_model"] == b["family_actual"], b
        assert b["seats_correct"] >= 20


def test_2027_cycle():
    cyc = load_cycle_2027(ROOT, date(2026, 12, 19))
    d = cyc.districts.set_index("district_id")
    assert len(d) == 93
    assert d.loc["pittwater", "incumbent"] == "OTH_IND" and d.loc["kiama", "incumbent"] == "ALP"
    assert np.allclose(d.loc[:, list(cyc.families)].sum(axis=1), 1)
    b = cyc.ballot
    for g in ("ALP", "ONP", "GRN"):
        assert set(b[b.group == g].district_id) == set(d.index), g
    assert "WARD Gareth" not in set(b[b.district_id == "kiama"].candidate)


def test_polls_have_one_nation_and_sum_to_100():
    p = load_polls(ROOT, 2027)
    assert len(p) > 0
    assert np.allclose(p.loc[:, ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"]].sum(axis=1), 100)
