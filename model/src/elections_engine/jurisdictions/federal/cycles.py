"""Engine cycles for the federal House: backtest folds (2022, 2025), calibration cycles (2019,
2022, 2025) and the next-election forecast cycle (2028, the expected year).

* districts: the previous election's first preferences on the election's boundaries
  (``results.prior_shares``: actual where a state had no redistribution, AEC notional where it
  did), by family. Parties that stood last time but not this time (``departed``) go to
  Other/Independent. Regions are states and territories, so the region shock is a state swing
  on top of the national one.
* incumbent: the family of the sitting member where they recontest; otherwise the family that
  held the seat (unchanged boundaries) or led the notional two-party count (redistributed seats).
  For the forecast cycle, the 2025 winners.
* One Nation pattern: its previous-election Senate vote by division, as log(division share /
  national share). It stood for the Senate everywhere, while its House coverage varied (59 of 151
  seats in 2019).
* ballot: in a backtest fold, the candidates who actually nominated (nominations close about
  three weeks before polling day, so this is known on election eve). For the forecast cycle, the
  2025 field: every Labor, Coalition, Greens and One Nation candidate's party (One Nation in all
  150) and every other 2025 candidate with at least 3%. Within a family, a candidate's weight is
  their party's previous share in the division (sitting independents their own), else a default.
* polls: national voting-intention polls (``data/federal/polls``), rows whose printed primaries
  sum to within 3 of 100, rescaled to 100.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ...cycle import Cycle
from ...groups import FAMILY_OF
from ...simulate import DEFAULT_GROUP_SHARE
from . import results as R

FAMILIES = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")
PREVIOUS = {2019: 2016, 2022: 2019, 2025: 2022, 2028: 2025}
POLLING_DAY = {2019: date(2019, 5, 18), 2022: date(2022, 5, 21), 2025: date(2025, 5, 3)}
MIN_OTHER_SHARE = 3.0
HOUSE = {"Newspoll-YouGov": "Newspoll", "Resolve Strategic": "Resolve", "RedBridge Group": "RedBridge"}


def _fam(g: str) -> str:
    f = FAMILY_OF.get(g, "OTH_IND")
    return f if f in FAMILIES else "OTH_IND"


def load_polls(repo_root, cycle: int, cutoff: date | None = None) -> pd.DataFrame:
    p = pd.read_csv(Path(repo_root) / f"data/federal/polls/federal_{cycle}_polls.csv")
    p = p[(p.printed_total - 100).abs() <= 3].copy()
    p["onp"] = p.onp.fillna(0.0)
    p["date"] = pd.to_datetime(p.fieldwork_end)
    if cutoff is not None:
        p = p[p.date < pd.Timestamp(cutoff)]
    out = pd.DataFrame({"date": p.date, "pollster": p.pollster.map(lambda s: HOUSE.get(s, s)),
                        "n": p.sample_size.fillna(1000).astype(float),
                        "ALP": p.alp, "LIB_NAT": p.lnp, "ONP": p.onp, "GRN": p.grn, "OTH_IND": p.oth}).astype({f: float for f in FAMILIES})
    tot = out.loc[:, list(FAMILIES)].sum(axis=1)
    out.loc[:, list(FAMILIES)] = out.loc[:, list(FAMILIES)].div(tot, axis=0) * 100
    return out.sort_values("date").reset_index(drop=True)


def senate_onp_log(repo_root, year: int) -> pd.Series:
    """log(One Nation Senate share in division / national One Nation Senate share), by division name."""
    s = R.read(repo_root, year, "SenateFirstPrefsByDivisionByVoteTypeDownload")
    s["votes"] = s.TotalVotes.astype(float)
    tot = s.groupby("DivisionNm").votes.sum()
    onp = s[s.PartyName.astype(str).str.upper().str.contains("ONE NATION")].groupby("DivisionNm").votes.sum()
    share = (onp / tot).reindex(tot.index)
    nat = onp.sum() / tot.sum()
    out = np.log(share / nat)
    # One Nation ran no Senate ticket in the territories in some years: use its House share there if it
    # stood, otherwise the lowest division value elsewhere. Clipped to [-2, 1.5] in log units.
    house = R.first_prefs(repo_root, year)
    h = house[house.group == "ONP"].groupby("DivisionNm").share.sum() / 100
    h_nat = house.loc[house.group == "ONP", "votes"].sum() / house.votes.sum()
    missing = out.index[out.isna()]
    out.loc[missing] = [np.log(h[d] / h_nat) if d in h.index and h[d] > 0 else out.min() for d in missing]
    return out.clip(-2.0, 1.5)


def _holders(repo_root, year: int, prior: pd.DataFrame) -> pd.Series:
    """Family holding each division going into ``year`` (see module docstring), by DivisionID."""
    fp = R.first_prefs(repo_root, year)
    hist = R.read(repo_root, year, "HouseFirstPrefsByCandidateByVoteTypeDownload")
    hist = hist[hist.HistoricElected.astype(str).eq("Y")].set_index("CandidateID")
    sitting = fp[fp.CandidateID.isin(hist.index)].groupby("DivisionID").group.first().map(_fam)
    prev = R.final_pairs(repo_root, PREVIOUS[year]).set_index("DivisionNm").winner_group.map(_fam)
    tpp = R.tpp(repo_root, year).set_index("DivisionID").prior_alp_tpp
    out = {}
    for r in prior.itertuples():
        if r.DivisionID in sitting.index:
            out[r.DivisionID] = sitting[r.DivisionID]
        elif r.source == "actual" and r.DivisionNm in prev.index:
            out[r.DivisionID] = prev[r.DivisionNm]
        else:
            out[r.DivisionID] = "ALP" if tpp.get(r.DivisionID, 50.0) > 50 else "LIB_NAT"
    return pd.Series(out)


def _district_frame(repo_root, year: int) -> pd.DataFrame:
    """Prior shares, holders, enrolment and the One Nation pattern for a fold or calibration year."""
    prev = PREVIOUS[year]
    p = R.prior_shares(repo_root, year, prev, by="family")
    for f in FAMILIES:
        if f not in p:
            p[f] = 0.0
    p["OTH_IND"] = p.OTH_IND + p.departed
    shares = p.loc[:, list(FAMILIES)].clip(lower=0) / 100
    shares = shares.div(shares.sum(axis=1), axis=0)
    enrol = R.enrolment(repo_root, year).set_index("DivisionID").Enrolment.astype(float)
    d = pd.concat([p[["DivisionID", "DivisionNm", "StateAb", "source"]], shares], axis=1)
    d = d.rename(columns={"DivisionID": "district_id", "DivisionNm": "district_name", "StateAb": "region_name"})
    d["enrolled_electors"] = d.district_id.map(enrol)
    d["incumbent"] = d.district_id.map(_holders(repo_root, year, p))
    onp = senate_onp_log(repo_root, prev)
    state_mean = d.groupby("region_name").district_name.transform(lambda s: onp.reindex(s).mean())
    d["onp_local_log"] = d.district_name.map(onp).fillna(state_mean).fillna(0.0)
    d["ONP"] = d.ONP.clip(lower=0.005)
    d.loc[:, list(FAMILIES)] = d.loc[:, list(FAMILIES)].div(d.loc[:, list(FAMILIES)].sum(axis=1), axis=0)
    return d


def _weights(repo_root, year: int) -> dict:
    """(DivisionNm, PartyAb or CandidateID) -> previous share (fraction), for within-family weights."""
    prev = R.first_prefs(repo_root, PREVIOUS[year])
    by_party = prev[prev.group != "IND"].groupby(["DivisionNm", "PartyAb"]).share.sum() / 100
    by_cand = prev.set_index("CandidateID").share / 100
    return {"party": by_party.to_dict(), "cand": by_cand.to_dict()}


def actual_ballot(repo_root, year: int) -> pd.DataFrame:
    fp = R.first_prefs(repo_root, year)
    w = _weights(repo_root, year)
    rows = []
    for r in fp.itertuples():
        wt = w["cand"].get(r.CandidateID) or w["party"].get((r.DivisionNm, r.PartyAb)) or DEFAULT_GROUP_SHARE[r.group]
        rows.append({"district_id": r.DivisionID, "candidate": f"{r.GivenNm} {r.Surname}", "group": r.group,
                     "family": _fam(r.group), "weight": max(float(wt), 1e-3)})
    return pd.DataFrame(rows)


def outcome(repo_root, year: int) -> dict:
    fp = R.first_prefs(repo_root, year)
    fp["family"] = fp.group.map(_fam)
    prim = fp.pivot_table(index="DivisionID", columns="family", values="share", aggfunc="sum", fill_value=0.0)
    prim = prim.reindex(columns=list(FAMILIES)).fillna(0.0) / 100
    nat = fp.groupby("family").votes.sum()
    statewide = {f: float(100 * nat.get(f, 0.0) / nat.sum()) for f in FAMILIES}
    pairs_df = R.final_pairs(repo_root, year)
    pairs, winners = {}, {}
    for r in pairs_df.itertuples():
        wf, lf = _fam(r.winner_group), _fam(r.runner_group)
        winners[r.DivisionID] = wf
        pairs[r.DivisionID] = (frozenset({wf, lf}), wf, r.winner_2cp, lf)
    return {"primaries": prim, "statewide": statewide, "winners": winners, "pairs": pairs}


def load_fold(repo_root, year: int, cutoff: date | None = None) -> Cycle:
    """A backtest fold: the cycle as it stood on the eve of ``year``'s polling day."""
    cutoff = cutoff or POLLING_DAY[year]
    d = _district_frame(repo_root, year)
    polls = load_polls(repo_root, year, cutoff) if year in (2022, 2025) else pd.DataFrame()
    return Cycle(year=year, families=FAMILIES, cutoff=cutoff, polls=polls, districts=d,
                 ballot=actual_ballot(repo_root, year), outcome=outcome(repo_root, year))


def load_forecast_cycle(repo_root, cutoff: date) -> Cycle:
    """The next election (2028 expected) on the 2025 boundaries, with the 2025 field as the assumed ballot."""
    fp = R.first_prefs(repo_root, 2025)
    fp["family"] = fp.group.map(_fam)
    prim = fp.pivot_table(index=["DivisionID", "DivisionNm", "StateAb"], columns="family", values="share",
                          aggfunc="sum", fill_value=0.0).reindex(columns=list(FAMILIES), fill_value=0.0) / 100
    d = prim.reset_index().rename(columns={"DivisionID": "district_id", "DivisionNm": "district_name", "StateAb": "region_name"})
    d["enrolled_electors"] = d.district_id.map(R.enrolment(repo_root, 2025).set_index("DivisionID").Enrolment.astype(float))
    d["incumbent"] = d.district_id.map(R.final_pairs(repo_root, 2025).set_index("DivisionID").winner_group.map(_fam))
    onp = senate_onp_log(repo_root, 2025)
    d["onp_local_log"] = d.district_name.map(onp).fillna(0.0)
    d["ONP"] = d.ONP.clip(lower=0.005)
    d.loc[:, list(FAMILIES)] = d.loc[:, list(FAMILIES)].div(d.loc[:, list(FAMILIES)].sum(axis=1), axis=0)
    rows = []
    for did, g in fp.groupby("DivisionID"):
        for r in g.itertuples():
            if r.group in ("ALP", "LIB", "NAT", "GRN", "ONP") or r.share >= MIN_OTHER_SHARE:
                rows.append({"district_id": did, "candidate": f"{r.GivenNm} {r.Surname}", "group": r.group,
                             "family": _fam(r.group), "weight": max(r.share / 100, 1e-3)})
        if not (g.group == "ONP").any():
            rows.append({"district_id": did, "candidate": "One Nation (assumed)", "group": "ONP", "family": "ONP", "weight": 1.0})
    return Cycle(year=2028, families=FAMILIES, cutoff=cutoff, polls=load_polls(repo_root, 2028, cutoff),
                 districts=d, ballot=pd.DataFrame(rows))
