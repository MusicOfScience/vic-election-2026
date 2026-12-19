"""NSW optional-preference count: exhaustion matters and the blind folds hold up."""
from pathlib import Path

import numpy as np

from elections_engine.flows import affinity_matrix
from elections_engine.jurisdictions.nsw import count_check as C
from elections_engine.simulate import _candidate_irv, candidate_count
from elections_engine.state_flows import exhaustion_vector

REPO = Path(__file__).resolve().parents[2]


def test_exhaustion_none_is_the_compulsory_count():
    L = np.zeros((9, 9)); shares = np.array([0.4, 0.35, 0.15, 0.1]); groups = np.array([0, 1, 4, 8])
    assert _candidate_irv(shares, groups, L) == candidate_count(shares, groups, L)[:3]
    assert candidate_count(shares, groups, L)[3] == 1.0
    live = candidate_count(shares, groups, L, np.full(9, 0.5))[3]
    # IND (0.10) goes first: half exhausts, a third of the rest reaches GRN; then GRN's 0.15 + 0.05/3 go, half exhausting.
    assert np.isclose(live, 1 - 0.05 - 0.5 * (0.15 + 0.05 / 3))


def test_blind_folds_beat_the_compulsory_count():
    for year in (2019, 2023):
        r = C.run(REPO, year)
        v0, v1, v2 = (r["variants"][k] for k in ("V0_federal_flows_compulsory", "V1_federal_flows_with_exhaustion", "V2_state_flows_with_exhaustion"))
        assert r["blind"] and r["train_years"] and year not in r["train_years"]
        for v in (v1, v2):
            assert v["exhausted_mae_pct_formal"] < 2.5 < v0["exhausted_mae_pct_formal"]
            assert v["tcp_mae"] < v0["tcp_mae"]
            assert v["winner_accuracy"] >= 0.95


def test_exhaustion_rates_are_ordered_as_observed():
    e = C.fitted_inputs(REPO, 2027)["exhaustion"]
    assert e["GRN"] < e["ALP"] < e["LIB"] < e["NAT"]
    assert 0.4 < e["_pooled"] < 0.55
