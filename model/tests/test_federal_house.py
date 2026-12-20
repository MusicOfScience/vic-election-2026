"""Federal step 2: polls, cycles, flows from full counts and the training-only settings."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from elections_engine.flows import conditional
from elections_engine.jurisdictions.federal import cycles as C, forecast as F, results as R
from elections_engine.simulate import local_pattern

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("cycle,min_polls", [(2022, 150), (2025, 280), (2028, 180)])
def test_poll_files(cycle, min_polls):
    p = pd.read_csv(REPO / f"data/federal/polls/federal_{cycle}_polls.csv")
    assert len(p) >= min_polls
    ok = (p.printed_total - 100).abs() <= 3
    assert ok.mean() > 0.95
    loaded = C.load_polls(REPO, cycle)
    assert np.allclose(loaded[list(C.FAMILIES)].sum(axis=1), 100)


def test_backtest_polls_stop_before_polling_day():
    for y in (2022, 2025):
        assert C.load_polls(REPO, y, C.POLLING_DAY[y]).date.max() < pd.Timestamp(C.POLLING_DAY[y])


@pytest.mark.parametrize("year,seats", [(2019, 151), (2022, 151), (2025, 150)])
def test_fold_cycles(year, seats):
    c = C.load_fold(REPO, year)
    d = c.districts
    assert len(d) == seats and d.incumbent.notna().all()
    assert np.allclose(d[list(C.FAMILIES)].sum(axis=1), 1)
    assert set(d.region_name) == set(R.STATES)
    assert c.ballot.district_id.nunique() == seats
    assert d.onp_local_log.between(-2, 1.5).all()


def test_forecast_cycle_has_one_nation_everywhere():
    c = C.load_forecast_cycle(REPO, pd.Timestamp("2026-12-20").date())
    assert len(c.districts) == 150
    assert c.ballot.groupby("district_id").apply(lambda g: (g.group == "ONP").any()).all()


def test_transfers_reproduce_hunter_2025_nationals_split():
    t = R.transfers(REPO, 2025)
    h = t[(t.slug == R.first_prefs(REPO, 2025).query("DivisionNm == 'Hunter'").DivisionID.iloc[0]) & (t.source_group == "NAT")]
    to_onp = h.loc[h.destination_group == "ONP", "votes"].sum() / h.votes.sum()
    assert 0.79 < to_onp < 0.81


def test_full_count_flows_send_coalition_preferences_to_one_nation():
    from elections_engine.jurisdictions.federal.count_check import full_count_params
    p = full_count_params(REPO, 2025)
    assert conditional(p, "LIB", "ALP", "ONP") < 0.35
    assert conditional(p, "GRN", "ALP", "LIB") > 0.75


def test_personal_vote_cases_leave_out_members_elected_for_other_parties():
    cases = F.personal_vote_cases(REPO, (2025,))
    assert not set(cases.district) & {"Calare", "Moore", "Monash"}
    assert {"Warringah", "Kooyong", "Clark"} <= set(cases.district)


def test_greens_coefficient_default_unchanged_for_state_models():
    c = C.load_fold(REPO, 2022)
    a = local_pattern(c, {})
    b = local_pattern(c, {"spatial": {"grn_local_coef": 1.28}})
    assert np.allclose(a, b)


def test_saved_backtests_record_the_baseline():
    import json
    for y in (2022, 2025):
        b = json.loads((REPO / f"data/federal/backtests/house_{y}.json").read_text())
        assert b["train_years"] == list(F.TRAIN[y])
        assert 0 < b["hold_baseline_winner_accuracy"] < 1
        assert "winner_accuracy" in b["as_was"]
