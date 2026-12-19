"""NSW 2015-2023 results loaders: every count balances and totals match NSWEC."""
from pathlib import Path

import pandas as pd
import pytest

from elections_engine.flows import fit_spatial_flows
from elections_engine.jurisdictions.nsw import results as R
from elections_engine.rules import load_rules

REPO = Path(__file__).resolve().parents[2]
STATE_FORMAL = {2015: 4_404_334, 2019: 4_551_886, 2023: 4_701_930}
SEATS = {2015: {"LIB": 37, "ALP": 34, "NAT": 17, "GRN": 3, "IND": 2},
         2019: {"ALP": 36, "LIB": 35, "NAT": 13, "GRN": 3, "RMIN": 3, "IND": 3},
         2023: {"ALP": 45, "LIB": 25, "NAT": 11, "IND": 9, "GRN": 3}}


@pytest.mark.parametrize("year", R.YEARS)
def test_every_count_balances(year):
    d = R.distribution(REPO, year)
    formal = R.turnout(REPO, year).set_index("slug").formal_votes
    assert d.slug.nunique() == 93 and formal.sum() == STATE_FORMAL[year]
    for slug, g in d.groupby("slug"):
        prev, prev_ex = None, 0
        for k, cur in g.groupby("count"):
            cand = cur[cur.candidate != R.EXHAUSTED].set_index("candidate")
            if prev is None:
                assert cand.distributed.sum() == formal[slug]
                assert (cand.distributed == cand.progressive).all()
            else:
                ex = cur[cur.candidate == R.EXHAUSTED]
                ex_d, ex_p = int(ex.distributed.sum()), int(ex.progressive.sum())
                assert ex_p == prev_ex + ex_d
                assert (cand.progressive == prev.loc[cand.index] + cand.distributed).all()
                released = prev.drop(cand.index).sum()
                assert cand.distributed.sum() + ex_d == released
                prev_ex = ex_p
            prev = cand.progressive
        assert prev.sum() + prev_ex == formal[slug]


@pytest.mark.parametrize("year", R.YEARS)
def test_party_totals_match_nswec(year):
    c = R.candidates(REPO, year)
    official = pd.read_csv(REPO / f"data/nsw/history/{year}/la_party_formal.csv", keep_default_na=False).set_index("party_code").first_preference_votes
    got = c.assign(party=c.party.replace("", "IND")).groupby("party").first_preference_votes.sum()
    assert got.sort_index().to_dict() == official.sort_index().to_dict()


@pytest.mark.parametrize("year", R.YEARS)
def test_winners_and_seats(year):
    fp = R.final_pairs(REPO, year)
    assert fp.elected_flag_ok.all()
    assert fp.winner_group.value_counts().to_dict() == SEATS[year]
    out = R.outcome(REPO, year)
    assert len(out["winners"]) == 93 and abs(sum(out["statewide"].values()) - 100) < 1e-9


def test_transfers_show_optional_preferential_exhaustion():
    t = R.transfers(REPO, 2023)
    ex = t[t.destination_group == R.EXHAUSTED]
    rate = ex.votes.sum() / ex.released.sum()
    assert 0.3 < rate < 0.7          # NSW optional preferences: a large share of released ballots exhaust
    shares = t.groupby(["slug", "count"]).share.sum()
    assert (shares.sub(1).abs() < 1e-9).all()


@pytest.mark.parametrize("year", (2013, 2016, 2022, 2025))
def test_nsw_federal_flows_fit(year):
    rules = load_rules("nsw")
    p = fit_spatial_flows(rules.flow_dir(REPO / "model"), year, state=rules.flows["state"])
    assert p["observations"] >= 15
    assert p["positions"]["GRN"] < p["positions"]["ALP"] < p["positions"]["LIB"] < p["positions"]["NAT"]


def test_poll_files_have_the_documented_columns():
    cols = "fieldwork_start,fieldwork_end,pollster,sample_size,mode,alp,lnp,grn,onp,oth,tpp_alp,tpp_lnp,source_page,notes".split(",")
    for year in (2015, 2019, 2023, 2027):
        assert list(pd.read_csv(REPO / f"data/nsw/polls/nsw_{year}_polls.csv").columns) == cols
