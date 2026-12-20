"""Federal step 1: AEC loaders, notional priors, flow tables and the count check."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from elections_engine.flows import pairwise_observations
from elections_engine.jurisdictions.federal import count_check, results as R
from elections_engine.rules import load_rules

REPO = Path(__file__).resolve().parents[2]


def test_rules_file():
    r = load_rules("federal")
    assert r.assembly["seats"] == 150 and r.assembly["majority"] == 76
    assert sum(r.council["seats_per_region"].values()) == 40


@pytest.mark.parametrize("year,seats,alp,senate", [(2019, 151, 68, 40), (2022, 151, 77, 40), (2025, 150, 94, 40)])
def test_house_and_senate_totals(year, seats, alp, senate):
    m = R.members_elected(REPO, year)
    assert len(m) == seats and (m.group == "ALP").sum() == alp
    fp = R.first_prefs(REPO, year)
    assert fp.groupby("DivisionID").elected.sum().eq(1).all()
    assert len(R.senators_elected(REPO, year)) == senate
    s = R.senate_group_votes(REPO, year)
    assert set(s.StateAb) == set(R.STATES)


@pytest.mark.parametrize("year", R.YEARS)
def test_two_candidate_count_equals_formal_votes(year):
    fp = R.first_prefs(REPO, year).groupby("DivisionID").votes.sum()
    pairs = R.final_pairs(REPO, year).set_index("DivisionID")
    assert np.allclose(pairs.tcp_total, fp.loc[pairs.index])
    winners = R.first_prefs(REPO, year).query("elected").set_index("DivisionID").CandidateID
    assert (pairs.winner_id == winners.loc[pairs.index]).all()


@pytest.mark.parametrize("year,previous,tolerance,exceptions", [
    (2022, 2019, 0.02, {("Whitlam", "LP")}),  # Liberal replaced the 2019 Nationals candidate: AEC swing is against NP
    (2025, 2022, 0.02, {("Lingiari", "*"), ("Solomon", "*")}),  # NT: the AEC 2025 base differs from 2022 by up to 0.75
])
def test_swing_notional_matches_previous_result_where_boundaries_unchanged(year, previous, tolerance, exceptions):
    b = R.first_prefs(REPO, year)
    b = b[~b.StateAb.isin(R.REDISTRIBUTED[year]) & (b.group != "IND")]
    a = R.first_prefs(REPO, previous)
    prev = a[a.group != "IND"].groupby(["DivisionNm", "PartyAb"]).share.sum()
    bad = []
    for r in b.itertuples():
        err = abs((r.share - r.swing) - prev.get((r.DivisionNm, r.PartyAb), 0.0))
        if (r.DivisionNm, "*") in exceptions:
            assert err <= 0.75
            continue
        if err > tolerance and (r.DivisionNm, r.PartyAb) not in exceptions:
            bad.append((r.DivisionNm, r.PartyAb, round(err, 3)))
    assert not bad
    assert len(b) > 300


def test_prior_shares_cover_every_division():
    for year, prev in ((2022, 2019), (2025, 2022)):
        p = R.prior_shares(REPO, year, prev)
        assert len(p) == len(R.members_elected(REPO, year))
        assert set(p.loc[p.source == "aec_notional", "StateAb"]) <= set(R.REDISTRIBUTED[year])
        tot = p[["ALP", "LIB_NAT", "GRN", "ONP", "OTH_IND", "departed"]].sum(axis=1)
        assert tot.between(99.5, 100.5).all()


def test_prior_tpp_matches_previous_tpp_where_unchanged():
    t = R.tpp(REPO, 2022).set_index("DivisionNm")
    tp = R.tpp(REPO, 2019).set_index("DivisionNm")
    idx = t.index[~t.StateAb.isin(R.REDISTRIBUTED[2022])].intersection(tp.index)
    assert np.allclose(t.loc[idx, "prior_alp_tpp"], tp.loc[idx, "alp_tpp"], atol=0.02)


@pytest.mark.parametrize("year", [2022, 2025])
def test_generated_nsw_flow_tables_match_transcribed(year):
    gen = pairwise_observations(REPO / "data/federal/aec_flows/nsw", year, "nsw")
    old = pairwise_observations(REPO / "data/shared/aec_flows/nsw", year, "nsw")
    assert sorted(gen) == sorted(old)


def test_flow_tables_exist_for_every_state_and_year():
    for st in R.STATES:
        for y in R.YEARS:
            for k in ("tcp", "tpp"):
                assert (REPO / f"data/federal/aec_flows/{st.lower()}/{y}_{k}_{st.lower()}.csv").exists()


@pytest.mark.parametrize("year,min_winners,max_mae", [(2022, 138, 2.0), (2025, 144, 2.0)])
def test_blind_count_check(year, min_winners, max_mae):
    s = count_check.summarise(count_check.run(REPO, year))
    assert s["winner_right"] >= min_winners
    assert s["tcp_mae"] <= max_mae
