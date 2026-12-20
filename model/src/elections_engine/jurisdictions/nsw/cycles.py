"""Build engine cycles for NSW: the 2027 forecast cycle and the 2019 calibration cycle.

2027 (forecast):
* districts: the 93 districts on 2023 boundaries (no redistribution before 2027), with
  2023 first preferences by family as the local pattern. Kiama uses its September 2025
  by-election first preferences, because the 2023 winner (an independent) cannot recontest
  and the 2027 field resembles the by-election's. Incumbents follow the 2024-25 by-elections.
* One Nation geography: the 2023 Legislative Council One Nation map combined with five Census
  measures, with weights fitted on where One Nation's vote landed in VIC 2026
  (jurisdictions/nsw/demographics.py; docs/NSW_DEMOGRAPHICS.md). The earlier rule, the Council map
  damped by 0.92, stays available as ONP_PATTERN = "council_map".
* ballot (assumed until NSWEC publishes nominations in 2027): every 2023 Labor, Liberal,
  National and Greens candidate's party; One Nation in all 93 districts; every other 2023
  candidate with at least 3% of first preferences, as their group. Within a family, a
  candidate's weight is their 2023 share (One Nation has one candidate per district).
* polls: the 2027 cycle polls that report One Nation separately.

2019 (calibration of the regional and district spread): 2015 first preferences as the
local pattern, 2019 as the outcome. Both are on the 2013 boundaries. One Nation did not
stand in 2015, so it is folded into Other/Independent for this cycle.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ...cycle import Cycle
from ...groups import FAMILY_OF, group_of
from . import results as R
from .parties import PARTY_GROUP
from .regions import region_of

FAMILIES = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")
ONP_PERSISTENCE = 0.92
# One Nation's district pattern: "demographics" = the VIC 2026-fitted model of
# elections_engine.jurisdictions.nsw.demographics (2023 Council map plus five Census measures),
# adopted 20 December 2026 under that module's rule; "council_map" = the 2023 Council map damped by 0.92.
ONP_PATTERN = "demographics"
MIN_OTHER_SHARE = 0.03
# Seats that changed hands at a by-election since March 2023 (data/nsw/history/by_elections_since_2023.csv).
BY_ELECTION_INCUMBENT = {"pittwater": "OTH_IND", "kiama": "ALP"}
BY_ELECTION_PRIOR = ("kiama",)


def _fam(g: str) -> str:
    f = FAMILY_OF.get(g, "OTH_IND")
    return f if f in FAMILIES else "OTH_IND"


def _by_election_group(label: str) -> str:
    code = str(label or "").strip().upper()
    return PARTY_GROUP[code] if code in PARTY_GROUP else group_of(label)


def by_elections(repo_root) -> pd.DataFrame:
    b = pd.read_csv(R.data_root(repo_root) / "history/by_elections_since_2023.csv", keep_default_na=False)
    b["slug"] = b.district.str.lower().str.replace(" ", "-")
    b["group"] = b.party.map(_by_election_group)
    b["family"] = b.group.map(_fam)
    return b


def onp_local_log(repo_root, year: int = 2023) -> pd.Series:
    """log(ONP Council share in district / ONP Council share statewide), by district slug."""
    v = pd.read_csv(R.data_root(repo_root) / f"history/{year}/lc_votes_by_district.csv", keep_default_na=False)
    v["onp"] = v.group_name.str.upper().str.contains("ONE NATION")
    d = v.groupby("district").apply(lambda g: g.loc[g.onp, "votes"].sum() / g.formal_votes_district.iloc[0], include_groups=False)
    state = v.loc[v.onp, "votes"].sum() / v.groupby("district").formal_votes_district.first().sum()
    d.index = d.index.str.lower().str.replace(" ", "-")
    return np.log(np.clip(d, 1e-4, None) / state)


def load_polls(repo_root, year: int = 2027, cutoff: date | None = None) -> pd.DataFrame:
    p = pd.read_csv(R.data_root(repo_root) / f"polls/nsw_{year}_polls.csv")
    p = p[p.onp.notna()].copy()
    # A poll that prints no Others figure: Others is the remainder to 100.
    p["oth"] = p.oth.fillna(100 - p.loc[:, ["alp", "lnp", "onp", "grn"]].sum(axis=1))
    p["date"] = pd.to_datetime(p.fieldwork_end)
    if cutoff is not None:
        p = p[p.date <= pd.Timestamp(cutoff)]
    out = pd.DataFrame({"date": p.date, "pollster": p.pollster.str.split("/").str[0].str.strip(),
                        "n": p.sample_size.fillna(1000).astype(float),
                        "ALP": p.alp, "LIB_NAT": p.lnp, "ONP": p.onp, "GRN": p.grn, "OTH_IND": p.oth}).astype({f: float for f in FAMILIES})
    tot = out.loc[:, list(FAMILIES)].sum(axis=1)
    out.loc[:, list(FAMILIES)] = out.loc[:, list(FAMILIES)].div(tot, axis=0) * 100   # rows that print to 99 or 101
    return out.sort_values("date").reset_index(drop=True)


def _district_frame(repo_root, year: int, families) -> pd.DataFrame:
    prim = R.family_primaries(repo_root, year)
    if "ONP" not in families:
        prim["OTH_IND"] = prim["OTH_IND"] + prim["ONP"]
    prim = prim.loc[:, list(families)]
    t = R.turnout(repo_root, year).set_index("slug")
    fp = R.final_pairs(repo_root, year).set_index("slug")
    d = prim.reset_index().rename(columns={"slug": "district_id"})
    d["district_name"] = d.district_id.map(t.district)
    d["region_name"] = d.district_id.map(region_of)
    d["enrolled_electors"] = d.district_id.map(t.enrolment).astype(float)
    inc = fp.winner_family.map(lambda f: f if f in families else "OTH_IND")
    d["incumbent"] = d.district_id.map(inc)
    return d


def load_cycle_2027(repo_root, cutoff: date) -> Cycle:
    d = _district_frame(repo_root, 2023, FAMILIES)
    be = by_elections(repo_root)
    for slug in BY_ELECTION_PRIOR:
        sh = be[be.slug == slug].groupby("family").first_preference_votes.sum()
        sh = (sh / sh.sum()).reindex(FAMILIES).fillna(0.0)
        d.loc[d.district_id == slug, list(FAMILIES)] = sh.to_numpy()
    for slug, fam in BY_ELECTION_INCUMBENT.items():
        d.loc[d.district_id == slug, "incumbent"] = fam
    if ONP_PATTERN == "demographics":
        from .demographics import nsw_onp_pattern
        d["onp_local_log"] = d.district_id.map(nsw_onp_pattern(repo_root)).astype(float)
    else:
        onp = onp_local_log(repo_root)
        d["onp_local_log"] = ONP_PERSISTENCE * d.district_id.map(onp).astype(float)
    # ONP stood in only some 2023 districts; give the uncontested ones a floor share so the
    # local pattern is driven by onp_local_log, not by a zero.
    d["ONP"] = d.ONP.clip(lower=0.01)
    d.loc[:, list(FAMILIES)] = d.loc[:, list(FAMILIES)].div(d.loc[:, list(FAMILIES)].sum(axis=1), axis=0)

    c = R.candidates(repo_root, 2023)
    rows = []
    for slug, g in c.groupby("slug"):
        if slug in BY_ELECTION_PRIOR:
            g2 = be[be.slug == slug].copy()
            g2["share"] = g2.first_preference_votes / g2.first_preference_votes.sum()
            g = g2.rename(columns={"candidate": "candidate"})
        for r in g.itertuples():
            major = r.group in ("ALP", "LIB", "NAT", "GRN", "ONP")
            if major or r.share >= MIN_OTHER_SHARE:
                rows.append({"district_id": slug, "candidate": r.candidate, "group": r.group, "family": _fam(r.group),
                             "weight": max(float(r.share), 1e-3)})
        if not (g.group == "ONP").any():
            rows.append({"district_id": slug, "candidate": "One Nation (assumed)", "group": "ONP", "family": "ONP", "weight": 1.0})
    ballot = pd.DataFrame(rows)
    # one Labor and one Greens candidate per district is the rule; keep a district's two Coalition parties if both stood
    polls = load_polls(repo_root, 2027, cutoff)
    return Cycle(year=2027, families=FAMILIES, cutoff=cutoff, polls=polls, districts=d, ballot=ballot)


def load_calibration_cycle_2019(repo_root) -> Cycle:
    fam = ("ALP", "LIB_NAT", "GRN", "OTH_IND")
    d = _district_frame(repo_root, 2015, fam)
    out = R.outcome(repo_root, 2019)
    prim = out["primaries"].copy()
    prim["OTH_IND"] = prim["OTH_IND"] + prim["ONP"]
    state = dict(out["statewide"]); state["OTH_IND"] += state.pop("ONP")
    outcome = {"primaries": prim.loc[:, list(fam)], "statewide": state}
    return Cycle(year=2019, families=fam, cutoff=date(2019, 3, 23), polls=pd.DataFrame(), districts=d,
                 ballot=pd.DataFrame(), outcome=outcome)
