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


def test_personal_vote_retention_is_fitted_and_stable():
    from elections_engine.jurisdictions.nsw.forecast import personal_vote_retention
    rho = personal_vote_retention(ROOT)
    assert 0.40 < rho < 0.50
    # Out of sample for NSW: fitted on VIC alone, the 2019 NSW defences are far closer than the full swing.
    import pandas as pd
    c = pd.read_csv(ROOT / "data/shared/personal_vote/sitting_independents.csv")
    n = c[c.cycle == "NSW2019"]
    rho_vic = personal_vote_retention(ROOT, exclude=("NSW2019",))
    err = lambda r: float((n.prior_oth_ind_share * np.exp(r * n.statewide_oth_ind_log_change) - n.outcome_oth_ind_share).abs().mean())
    assert err(rho_vic) < err(1.0) / 3


def test_personal_vote_only_moves_held_seats():
    from elections_engine.simulate import simulate
    from elections_engine.jurisdictions.nsw.forecast import config
    cyc = load_cycle_2027(ROOT, date(2026, 12, 19))
    cfg = config(ROOT)
    cfg["count"] = {"mode": "family", "concentration": 72}
    from elections_engine.jurisdictions.vic.cycles import load_cycle  # noqa: F401  (import check only)
    cyc.preference_prior = np.full((5, 5), 0.2)
    base = dict(cfg, spatial={k: v for k, v in cfg["spatial"].items() if k != "personal_vote"})
    a = simulate(cyc, base, sims=60, seed=1)
    b = simulate(cyc, cfg, sims=60, seed=1)
    held = (cyc.districts.incumbent == "OTH_IND").to_numpy()
    j = list(cyc.families).index("OTH_IND")
    assert np.allclose(a.primary[~held, j], b.primary[~held, j], atol=0.02)
    assert (b.primary[held, j] > a.primary[held, j]).all()   # statewide Others fell, so a personal vote holds them up
