"""Full-forecast backtests for NSW: the whole poll-to-seat chain, run as it would have been on election eve.

Every fold uses only what existed before its polling day:

* polls: the term's published voting-intention polls with fieldwork ending before polling day
  (the election-day exit poll is left out);
* districts: the previous election's first preferences on the same boundaries (for 2023, the 2019 result re-cut
  onto the 2021 boundaries in Antony Green's NSW Parliamentary Research Service paper), with incumbents
  updated for by-elections that changed party. Where the new member did not stand at the previous
  general election, the by-election's first preferences and field replace that district's prior
  and ballot (the 2027 forecast does the same for Kiama);
* ballot: assumed exactly as the 2027 forecast assumes it (the previous election's field), so the
  fold tests the pipeline as it runs today;
* spatial spread and incumbency: VIC cycles held before the fold (staged-run leave-one-out fit);
* personal vote: the sitting-independent defences held before the fold;
* count: flows and exhaustion fitted on earlier NSW counts and the previous federal election
  (``count_check.fitted_inputs``);
* poll error widths, trend and house-effect settings: the 2027 configuration, unchanged. These
  were chosen in December 2026 from VIC replays that include later cycles; that is the one
  setting a fold does not re-derive.

Each fold is scored twice: as it was, and with the statewide vote set to the actual result
(which isolates the district and count model from the polling miss).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ...cycle import Cycle
from ...flows import affinity_matrix
from ...groups import FAMILY_OF
from ...score import score
from ...simulate import simulate
from ...state_flows import exhaustion_vector
from . import results as R
from .count_check import fitted_inputs
from .cycles import _by_election_group, _district_frame, _fam
from .forecast import POLL_ERROR_SD, personal_vote_retention

POLLING_DAY = {2019: date(2019, 3, 23), 2023: date(2023, 3, 25)}
# 2023 is on the 2021 boundaries, so its base is the 2019 result re-cut onto them (NOTIONAL_2019).
BASE_YEAR = {2019: 2015, 2023: 2019}
NOTIONAL_2019 = "history/notional_2019_on_2021_boundaries.csv"
# Party labels as printed in the notional tables, mapped to engine groups (as parties.PARTY_GROUP does for NSWEC codes).
NOTIONAL_PARTY_GROUP = {
    "Liberal Party": "LIB", "National Party": "NAT", "Labor Party": "ALP", "Country Labor": "ALP", "Greens": "GRN",
    "Pauline Hanson's One Nation": "ONP", "Shooters and Fishers Party": "RMIN", "Christian Democratic Party": "RMIN",
    "Australian Conservatives": "RMIN", "Liberal Democratic Party": "RMIN", "Small Business Party": "RMIN",
    "Australia First": "RMIN", "Animal Justice Party": "LMIN", "Keep Sydney Open": "LMIN", "Sustainable Australia": "LMIN",
    "Flux": "LMIN", "Socialist Alliance": "VS", "Independent": "IND", "Others": "IND"}
FAMILIES_4 = ("ALP", "LIB_NAT", "GRN", "OTH_IND")
# Seats that changed party at a by-election during the term (List of NSW state by-elections), and the
# file of their by-election first preferences. In both 2019 cases the new member had not stood in 2015.
BY_ELECTION_INCUMBENT = {2019: {"orange": "OTH_IND", "wagga-wagga": "OTH_IND"}, 2023: {"bega": "ALP"}}
BY_ELECTION_FILE = {2019: "history/by_elections_2015_2019.csv", 2023: "history/by_elections_2019_2023.csv"}
# VIC staged-run fit trained on the VIC cycles held before the fold's polling day.
VIC_SPATIAL = {2019: "model/data/engine_v2/staged_run/2022.json",   # leave-2022-out fit = VIC 2010, 2014, 2018
               2023: "model/data/engine_v2/staged_run/2026.json"}   # VIC 2010-2022, all before March 2023
# Like the 2027 run, a fold takes the larger of the VIC spread and the NSW 2015 -> 2019 calibration where the
# latter existed before polling day (2023 only).
NSW_CALIBRATION = {2019: False, 2023: True}
# Sitting-independent defences that happened after the fold's polling day.
PERSONAL_VOTE_EXCLUDE = {2019: ("VIC2022", "NSW2019"), 2023: ()}
HOUSE = {"YouGov-Galaxy": "Galaxy", "UComms-ReachTEL": "ReachTEL", "Fairfax-ReachTEL": "ReachTEL"}
MIN_OTHER_SHARE = 0.03


def load_polls(repo_root, year: int, families=FAMILIES_4) -> pd.DataFrame:
    p = pd.read_csv(R.data_root(repo_root) / f"polls/nsw_{year}_polls.csv")
    p["date"] = pd.to_datetime(p.fieldwork_end)
    p = p[p.date < pd.Timestamp(POLLING_DAY[year])].copy()
    p = p[p.loc[:, ["alp", "lnp", "grn"]].notna().all(axis=1)]   # a poll that printed only two-party preferred
    oth = p.oth.fillna(0) + (p.onp.fillna(0) if "ONP" not in families else 0)
    out = pd.DataFrame({"date": p.date, "pollster": p.pollster.map(lambda s: HOUSE.get(s, s)),
                        "n": p.sample_size.fillna(1000).astype(float),
                        "ALP": p.alp, "LIB_NAT": p.lnp, "GRN": p.grn, "OTH_IND": oth}).astype({f: float for f in families})
    out.loc[:, list(families)] = out.loc[:, list(families)].div(out.loc[:, list(families)].sum(axis=1), axis=0) * 100
    return out.sort_values("date").reset_index(drop=True)


def assumed_ballot(repo_root, base_year: int, families) -> pd.DataFrame:
    """The 2027 rule applied to the base year: every major-party candidate's party, and every other
    candidate with at least 3% as their group; within a family, weights are base-year shares."""
    c = R.candidates(repo_root, base_year)
    rows = []
    for r in c.itertuples():
        major = r.group in ("ALP", "LIB", "NAT", "GRN", "ONP")
        if major or r.share >= MIN_OTHER_SHARE:
            fam = FAMILY_OF.get(r.group, "OTH_IND")
            rows.append({"district_id": r.slug, "candidate": r.candidate, "group": r.group,
                         "family": fam if fam in families else "OTH_IND", "weight": max(float(r.share), 1e-3)})
    return pd.DataFrame(rows)


def notional(repo_root) -> pd.DataFrame:
    n = pd.read_csv(R.data_root(repo_root) / NOTIONAL_2019, keep_default_na=False)
    n["group"] = n.party.map(lambda p: NOTIONAL_PARTY_GROUP.get(p, "IND" if p.endswith("(IND)") else None))
    if n.group.isna().any():
        raise KeyError(f"unmapped notional party labels: {sorted(n.party[n.group.isna()].unique())}")
    n["share"] = n.first_preference_votes / n.formal_votes
    return n


def notional_frame(repo_root, families) -> pd.DataFrame:
    """The 2019 result on the 2021 boundaries, as _district_frame gives an actual result. The holder is the
    family with the most two-candidate votes (Liberal and National summed)."""
    from .regions import region_of
    n = notional(repo_root)
    n["family"] = n.group.map(lambda g: FAMILY_OF.get(g, "OTH_IND")).where(lambda f: f.isin(families), "OTH_IND")
    prim = n.pivot_table(index="slug", columns="family", values="share", aggfunc="sum").reindex(columns=list(families)).fillna(0.0)
    tcp = pd.to_numeric(n.two_candidate_votes, errors="coerce").fillna(0)
    holder = n.assign(tcp=tcp).groupby(["slug", "family"]).tcp.sum().unstack().idxmax(axis=1)
    first = n.groupby("slug").first()
    d = prim.reset_index().rename(columns={"slug": "district_id"})
    d["district_name"] = d.district_id.map(first.district)
    d["region_name"] = d.district_id.map(region_of)
    d["enrolled_electors"] = d.district_id.map(first.enrolment).astype(float)
    d["incumbent"] = d.district_id.map(holder)
    return d


def notional_ballot(repo_root, families) -> pd.DataFrame:
    """The 2027 ballot rule applied to the notional result: each major party, and every other row with at least 3%."""
    n = notional(repo_root)
    keep = n.group.isin(["ALP", "LIB", "NAT", "GRN", "ONP"]) | (n.share >= MIN_OTHER_SHARE)
    n = n[keep]
    fam = n.group.map(lambda g: FAMILY_OF.get(g, "OTH_IND")).where(lambda f: f.isin(families), "OTH_IND")
    return pd.DataFrame({"district_id": n.slug, "candidate": n.party, "group": n.group, "family": fam,
                         "weight": n.share.clip(lower=1e-3)}).reset_index(drop=True)


def outcome(repo_root, year: int, families) -> dict:
    out = R.outcome(repo_root, year)
    fold = lambda f: f if f in families else "OTH_IND"
    prim = out["primaries"].copy()
    if "ONP" not in families:
        prim["OTH_IND"] = prim["OTH_IND"] + prim["ONP"]
    state = dict(out["statewide"])
    if "ONP" not in families:
        state["OTH_IND"] += state.pop("ONP")
    pairs = {s: (frozenset(fold(x) for x in p[0]), fold(p[1]), p[2], fold(p[3])) for s, p in out["pairs"].items()}
    return {"primaries": prim.loc[:, list(families)], "statewide": state,
            "winners": {s: fold(w) for s, w in out["winners"].items()}, "pairs": pairs, "formal": out["formal"]}


def by_election_results(repo_root, year: int) -> pd.DataFrame:
    b = pd.read_csv(R.data_root(repo_root) / BY_ELECTION_FILE[year], keep_default_na=False)
    b["slug"] = b.district.str.lower().str.replace(" ", "-")
    b["group"] = b.party.map(_by_election_group)
    b["family"] = b.group.map(_fam)
    b["share"] = b.first_preference_votes / b.groupby("slug").first_preference_votes.transform("sum")
    return b


def load_fold(repo_root, year: int) -> Cycle:
    fam = FAMILIES_4
    if year == 2023:
        d, ballot = notional_frame(repo_root, fam), notional_ballot(repo_root, fam)
    else:
        d, ballot = _district_frame(repo_root, BASE_YEAR[year], fam), assumed_ballot(repo_root, BASE_YEAR[year], fam)
    be = by_election_results(repo_root, year)
    for slug, f in BY_ELECTION_INCUMBENT[year].items():
        d.loc[d.district_id == slug, "incumbent"] = f
        g = be[be.slug == slug].copy()
        g["family"] = g.family.where(g.family.isin(fam), "OTH_IND")
        sh = g.groupby("family").share.sum().reindex(fam).fillna(0.0)
        d.loc[d.district_id == slug, list(fam)] = sh.to_numpy()
        keep = (g.group.isin(["ALP", "LIB", "NAT", "GRN", "ONP"])) | (g.share >= MIN_OTHER_SHARE)
        rows = pd.DataFrame({"district_id": slug, "candidate": g.candidate, "group": g.group, "family": g.family,
                             "weight": g.share.clip(lower=1e-3)})[keep.to_numpy()]
        ballot = pd.concat([ballot[ballot.district_id != slug], rows], ignore_index=True)
    polls = load_polls(repo_root, year, fam)
    cutoff = POLLING_DAY[year] - pd.Timedelta(days=1)
    return Cycle(year=year, families=fam, cutoff=cutoff.date() if hasattr(cutoff, "date") else cutoff,
                 polls=polls, districts=d, ballot=ballot, outcome=outcome(repo_root, year, fam))


def config(repo_root, year: int, families=FAMILIES_4) -> dict:
    vic = json.loads((Path(repo_root) / VIC_SPATIAL[year]).read_text())["spatial_fit"]
    if NSW_CALIBRATION[year]:
        from ...calibrate import fit_spatial, residuals
        from .cycles import load_calibration_cycle_2019
        c19 = load_calibration_cycle_2019(repo_root)
        nsw = fit_spatial([residuals(c19, {})], c19.families)
        vic = {"incumbency": vic["incumbency"],
               "region_sd": {f: max(nsw["region_sd"][f], vic["region_sd"][f]) for f in families},
               "district_sd": {f: max(nsw["district_sd"][f], vic["district_sd"][f]) for f in families}}
    rho = personal_vote_retention(repo_root, exclude=PERSONAL_VOTE_EXCLUDE[year])
    return {"poll": {"mode": "v2", "half_life": 21, "trend": True, "trend_damping": 0.5,
                     "error_sd": {f: POLL_ERROR_SD[f] for f in families}, "rho_alp_coalition": -0.5},
            "spatial": {"region_sd": {f: vic["region_sd"][f] for f in families},
                        "district_sd": {f: vic["district_sd"][f] for f in families},
                        "incumbency": vic["incumbency"], "personal_vote": {"OTH_IND": round(rho, 4)}},
            "count": {"mode": "candidate", "state_noise": 0.25, "district_noise": 0.25}}


def _hold_baseline(cyc: Cycle) -> float:
    """Share of districts won by the family that held them going in (the naive benchmark)."""
    d = cyc.districts.set_index("district_id")
    w = cyc.outcome["winners"]
    return round(float(np.mean([d.loc[s, "incumbent"] == w[s] for s in d.index])), 4)


def run_fold(repo_root, year: int, sims: int = 2000, seed: int = 20270313) -> dict:
    cyc = load_fold(repo_root, year)
    cfg = config(repo_root, year)
    fit = fitted_inputs(repo_root, year)
    L = affinity_matrix(fit["state"])
    e = exhaustion_vector(fit["exhaustion"])
    actual = np.array([cyc.outcome["statewide"][f] for f in cyc.families]) / 100
    settings = {}
    for name, oracle in (("as_was", None), ("statewide_actual", actual)):
        res = simulate(cyc, cfg, sims=sims, seed=seed, oracle_state=oracle, flow_affinity=L, exhaustion=e)
        s = score(cyc, res)
        ch = res.chamber
        coal = ch[:, list(res.families).index("LIB_NAT")]
        s["coalition_majority_prob"] = round(float((coal >= 47).mean()), 3)
        # Calibration of the seat calls: the mean probability given to each district's favourite,
        # against the share of favourites that won (equal when the calls are well calibrated).
        s["favourite_mean_prob"] = round(float(res.win.max(axis=1).mean()), 4)
        s["statewide_centre_pct"] = {f: round(100 * float(res.state_centre[j]), 2) for j, f in enumerate(res.families)}
        s["seats_p10_p90"] = {f: [float(np.quantile(ch[:, j], .1)), float(np.quantile(ch[:, j], .9))] for j, f in enumerate(res.families)}
        settings[name] = s
    return {"year": year, "polling_day": POLLING_DAY[year].isoformat(), "base_year": BASE_YEAR[year],
            "polls_used": int(len(cyc.polls)), "latest_poll": cyc.polls.date.max().date().isoformat(),
            "actual_statewide_pct": {f: round(float(v), 2) for f, v in cyc.outcome["statewide"].items()},
            "hold_baseline_winner_accuracy": _hold_baseline(cyc),
            "config": cfg, "count_train_years": fit["train_years"], "sims": sims, "seed": seed, "settings": settings}
