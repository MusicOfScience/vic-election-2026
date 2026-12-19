"""One data contract for every Victorian Assembly cycle (2010-2026).

``load_cycle`` returns pre-election inputs (polls, prior-election baseline,
ballot, incumbency, regions) and, separately, the outcome used only for
scoring.  Outcome tables are never read by the forecasting functions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .groups import FAMILY_OF, group_of

FAMILIES_2026 = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")
FAMILIES_HIST = ("ALP", "LIB_NAT", "GRN", "OTH_IND")
ELECTION_DATE = {2010: "2010-11-27", 2014: "2014-11-29", 2018: "2018-11-24", 2022: "2022-11-26", 2026: "2026-11-28"}
CUTOFF = {2010: "2010-11-26", 2014: "2014-11-28", 2018: "2018-11-23", 2022: "2022-11-25", 2026: "2026-11-27"}
_FAMILY_LABEL = {"ALP": "ALP", "Coalition": "LIB_NAT", "Greens": "GRN", "One Nation": "ONP", "Other/Independent": "OTH_IND"}


@dataclass
class Cycle:
    year: int
    families: tuple[str, ...]
    cutoff: date
    polls: pd.DataFrame                 # date, pollster, n, <family shares in %>
    districts: pd.DataFrame             # district_id, name, region, incumbent, <prior family shares, sum 1>
    ballot: pd.DataFrame                # district_id, candidate, group, family
    group_priors: dict = field(default_factory=dict)   # group -> mean district share when contesting (prior cycle)
    district_group_priors: dict = field(default_factory=dict)  # (district, group) -> prior-cycle share
    outcome: dict | None = None         # scoring only


def _root(root) -> Path:
    root = Path(root)
    return root if (root / "data/processed").exists() else root / "model"


def _norm(frame: pd.DataFrame, cols) -> pd.DataFrame:
    v = frame.loc[:, list(cols)].to_numpy(float).clip(0, None)
    frame.loc[:, list(cols)] = v / v.sum(axis=1, keepdims=True)
    return frame


def _region_lookup(m: Path) -> dict:
    mem = pd.read_csv(m / "data/processed/district_region_membership_2026.csv")
    return dict(zip(mem.district_name.str.lower(), mem.region_name))


def _candidates(m: Path, year: int) -> pd.DataFrame:
    c = pd.read_csv(m / f"data/processed/vec_{year}_assembly_candidate_primaries.csv")
    if "contest" in c:
        c = c[c.contest.eq("general-election")]
    c["group"] = [("IND" if bool(ind) else group_of(p)) if isinstance(ind, (bool, np.bool_)) else group_of(p)
                  for p, ind in zip(c.party_raw, c.get("independent_status", pd.Series([None] * len(c))))]
    c["family"] = c.group.map(FAMILY_OF)
    return c


def _group_priors(cands: pd.DataFrame) -> tuple[dict, dict]:
    share = cands.first_preference_votes / cands.formal_votes
    frame = cands.assign(share=share)
    means = frame.groupby("group").share.mean().to_dict()
    by_district = frame.groupby(["district_name", "group"]).share.max()
    return means, {(d.lower(), g): float(v) for (d, g), v in by_district.items()}


def _family_outcome(cands: pd.DataFrame, families) -> pd.DataFrame:
    fam = cands.assign(f=cands.family.where(cands.family.isin(families), "OTH_IND"))
    t = fam.pivot_table(index="district_id", columns="f", values="first_preference_votes", aggfunc="sum").fillna(0)
    for f in families:
        if f not in t:
            t[f] = 0.0
    return t.loc[:, list(families)].div(t.sum(axis=1), axis=0)


def _outcome(m: Path, year: int, families) -> dict:
    if year == 2026:
        r = pd.read_csv(m / "data/validation/postelection-2026/vec_2026_assembly_results.csv")
        groups = {"ALP": "ALP", "LIB": "LIB_NAT", "NAT": "LIB_NAT", "ONP": "ONP", "GRN": "GRN", "VS": "OTH_IND",
                  "FF": "OTH_IND", "IND": "OTH_IND", "OTH": "OTH_IND"}
        prim = pd.DataFrame(0.0, index=r.district_id, columns=list(families))
        for g, f in groups.items():
            prim[f] += r[f"votes_{g.lower()}"].to_numpy(float)
        prim = prim.div(prim.sum(axis=1), axis=0)
        winfam = {"Liberal": "LIB_NAT", "The Nationals": "LIB_NAT", "Australian Labor Party": "ALP", "The Greens": "GRN", "One Nation Victoria": "ONP"}
        fam2 = lambda g: {"LIB": "LIB_NAT", "NAT": "LIB_NAT", "FF": "OTH_IND", "VS": "OTH_IND", "IND": "OTH_IND", "OTH": "OTH_IND"}.get(g, g)
        pairs = {}
        for row in r.itertuples():
            if isinstance(row.final_pair_a, str) and row.final_pair_a:
                a, b = fam2(row.final_pair_a), fam2(row.final_pair_b)
                pairs[row.district_id] = (frozenset({a, b}), a, row.final_pair_a_votes / row.formal_votes * 100, b)
        winners = dict(zip(r.district_id, r.elected_party.map(winfam)))
        votes = dict(zip(r.district_id, r.formal_votes))
    else:
        c = _candidates(m, year)
        prim = _family_outcome(c, families)
        votes = c.groupby("district_id").formal_votes.first().to_dict()
        fp = pd.read_csv(m / f"data/processed/vec_{year}_assembly_final_pairs.csv")
        if year == 2022:
            fp = fp[fp.district_id.isin(prim.index)]
        winners = dict(zip(fp.district_id, fp.elected_party_family.map(_FAMILY_LABEL)))
        pairs = {}
        for row in fp.itertuples():
            if pd.notna(row.finalist_1_votes) and pd.notna(row.finalist_2_votes):
                a, b = _FAMILY_LABEL.get(row.finalist_1_party_family), _FAMILY_LABEL.get(row.finalist_2_party_family)
                if a not in families:
                    a = "OTH_IND"
                if b not in families:
                    b = "OTH_IND"
                tot = row.finalist_1_votes + row.finalist_2_votes
                pairs[row.district_id] = (frozenset({a, b}), a, row.finalist_1_votes / tot * 100, b)
        winners = {k: (v if v in families else "OTH_IND") for k, v in winners.items() if isinstance(v, str)}
    state = (prim.mul(pd.Series(votes), axis=0).sum() / sum(votes[d] for d in prim.index)).loc[list(families)].to_numpy() * 100
    return {"primaries": prim, "winners": winners, "pairs": pairs, "statewide": dict(zip(families, state)), "formal": votes}


def _historical_polls(m: Path, year: int) -> pd.DataFrame:
    name = {2010: "historical-replay-2010-poll-observations.json", 2014: "historical-replay-2014-poll-observations.json"}.get(
        year, "historical-replay-poll-observations.json")
    obs = json.loads((m / "data/validation" / name).read_text())["observations"]
    rows = []
    for o in obs:
        if o.get("cycleId") != f"vic_la_{year}" or not o.get("replayEligible"):
            continue
        s = o["primaryShares"]
        rows.append({"date": pd.Timestamp(o["evidenceAvailableByDate"]), "pollster": o.get("sourceFamily") or o["sourceId"].split("-")[0],
                     "n": float(o.get("sampleSize") or 1000), **{f: float(s.get(f, 0.0)) for f in FAMILIES_HIST}})
    return pd.DataFrame(rows)


def polls_2026(stage_model_dir: Path, include_held: bool = False) -> pd.DataFrame:
    """Polls exactly as the 27 November release saw them (plus, optionally, the two held final polls)."""
    import sys
    from ..polling.benchmark import eligible_poll_events
    ev = pd.read_csv(stage_model_dir / "data/processed/poll_events_seed.csv")
    es = pd.read_csv(stage_model_dir / "data/processed/poll_estimates_seed.csv")
    if include_held:
        sys.path.insert(0, str(stage_model_dir / "scripts"))
        from run_current_evidence_shadow import _scenario_registry
        review = json.loads((stage_model_dir.parent / "metadata/election-eve-poll-review-2026-11-27.json").read_text())
        held = [p for p in review["polls"] if p["id"] not in set(ev.poll_id)]
        ev, es = _scenario_registry(ev, es, held)
    events, harmonised = eligible_poll_events(ev, es)
    wide = harmonised.pivot(index="poll_id", columns="party_id", values="primary_pct")
    events = events.set_index("poll_id").loc[wide.index]
    out = pd.DataFrame({"date": pd.to_datetime(events.fieldwork_mid), "pollster": events.pollster,
                        "n": events.effective_sample_size.fillna(events.sample_size).astype(float)})
    for f in FAMILIES_2026:
        out[f] = wide[f].to_numpy(float)
    return out.reset_index(drop=True)


def load_cycle(root, year: int, *, stage_model_dir: Path | None = None, include_held_polls: bool = False,
               with_outcome: bool = True) -> Cycle:
    m = _root(root)
    regions = _region_lookup(m)
    if year == 2026:
        if stage_model_dir is None:
            raise ValueError("2026 needs the staged 27 November inputs (stage_eve_inputs.sh)")
        from ..forecast_2026 import build_assembly_seed, load_forecast_config
        seed = build_assembly_seed(stage_model_dir, load_forecast_config(stage_model_dir))
        families = FAMILIES_2026
        d = seed.loc[:, ["district_id", "district_name", "region_name", *families, "onp_local_log", "enrolled_electors"]].copy()
        fp22 = pd.read_csv(m / "data/processed/vec_2022_assembly_final_pairs.csv")
        d["incumbent"] = d.district_id.map(dict(zip(fp22.district_id, fp22.elected_party_family.map(_FAMILY_LABEL)))).fillna("")
        r = pd.read_csv(m / "data/validation/postelection-2026/vec_2026_assembly_results.csv")
        # Ballot: candidates nominated (public before polling day). Vote columns are not read here.
        ballot = []
        for row in r.itertuples():
            for g, col in (("ALP", "votes_alp"), ("LIB", "votes_lib"), ("NAT", "votes_nat"), ("ONP", "votes_onp"), ("GRN", "votes_grn"),
                           ("VS", "votes_vs"), ("RMIN", "votes_ff")):
                if getattr(row, col) > 0:  # presence only, i.e. the nomination list
                    ballot.append((row.district_id, g, g))
        nominations = _nominations_2026(m)
        if nominations is not None:
            ballot = nominations
        ballot = pd.DataFrame(ballot, columns=["district_id", "candidate", "group"])
        polls = polls_2026(stage_model_dir, include_held_polls)
        prior = _candidates(m, 2022)
    else:
        families = FAMILIES_HIST
        if year == 2010:
            li = pd.read_csv(m / "data/validation/historical-replay-2010-local-inputs.csv")
            d = li.rename(columns={"prior_alp_share": "ALP", "prior_lib_nat_share": "LIB_NAT", "prior_grn_share": "GRN", "prior_oth_ind_share": "OTH_IND",
                                   "incumbent_party_family": "incumbent"})
        elif year == 2014:
            li = pd.read_csv(m / "data/validation/historical-replay-2014-local-inputs.csv")
            d = li.rename(columns={f"local_{f}": f for f in families}).rename(columns={"incumbent_party_family": "incumbent"})
        elif year == 2018:
            c14 = _candidates(m, 2014)
            d = _family_outcome(c14, families).reset_index()
            d["district_name"] = d.district_id.map(c14.groupby("district_id").district_name.first())
            fp14 = pd.read_csv(m / "data/processed/vec_2014_assembly_final_pairs.csv")
            d["incumbent"] = d.district_id.map(dict(zip(fp14.district_id, fp14.elected_party_family.map(_FAMILY_LABEL))))
        else:
            li = pd.read_csv(m / "data/validation/historical-replay-2022-local-inputs.csv")
            d = li.rename(columns={f"aec_local_{f.lower()}": f for f in families})
            if "ONP" in d:
                pass
            d["OTH_IND"] = d["OTH_IND"] + li.get("aec_local_onp", 0)
            fp18 = pd.read_csv(m / "data/processed/vec_2018_assembly_final_pairs.csv")
            d["incumbent"] = d.district_name.str.lower().map(dict(zip(fp18.district_name.str.lower(), fp18.elected_party_family.map(_FAMILY_LABEL))))
        d = d.loc[:, ["district_id", "district_name", *families, "incumbent"]].copy()
        d["incumbent"] = d.incumbent.map(lambda v: _FAMILY_LABEL.get(v, v)).fillna("")
        d["region_name"] = d.district_name.str.lower().map(regions).fillna("unmatched")
        d["enrolled_electors"] = 1.0
        cands = _candidates(m, year)
        if year == 2022:
            d = d[d.district_id.isin(cands.district_id)]
        ballot = cands.loc[:, ["district_id", "candidate_name", "group"]].rename(columns={"candidate_name": "candidate"})
        polls = _historical_polls(m, year)
        prior = _candidates(m, year - 4) if year > 2010 else None
    d = _norm(d.reset_index(drop=True), families)
    ballot["family"] = ballot.group.map(FAMILY_OF)
    if ballot.family.isin(families).sum() != len(ballot):
        ballot.loc[~ballot.family.isin(families), "family"] = "OTH_IND"
    gp, dgp = _group_priors(prior) if prior is not None else ({}, {})
    cyc = Cycle(year, families, pd.Timestamp(CUTOFF[year]).date(), polls, d, ballot, gp, dgp)
    if with_outcome:
        cyc.outcome = _outcome(m, year, families)
    return cyc


def _nominations_2026(m: Path):
    """Candidate list for 2026 from the captured VEC per-district pages (names and parties only)."""
    path = m / "data/validation/postelection-2026/vec_2026_assembly_candidates.csv"
    if not path.exists():
        return None
    c = pd.read_csv(path)
    return [(r.district_id, r.candidate, group_of(r.party) if isinstance(r.party, str) and r.party else "IND") for r in c.itertuples()]
