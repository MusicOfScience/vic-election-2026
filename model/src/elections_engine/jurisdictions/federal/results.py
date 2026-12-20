"""AEC federal results loaders (House and Senate), read from data/federal/aec/<year>/.

Files are the raw AEC downloads (model/scripts/fetch_aec_federal.py); the first line
of each is the AEC generation stamp and is skipped.

Notional prior results. For a division whose boundaries changed, the AEC computes each
candidate's swing against its own notional result on the new boundaries, so
``share - swing`` is the notional previous share of that party (0 for a party that did
not stand before). Parties that stood before but not this time are missing from the
file; their combined notional share is the remainder to 100 and is reported as
``departed``. ``notional_prior`` returns these by group, and the tests check them against
the actual previous result in states that had no redistribution.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from ...groups import FAMILY_OF, group_of

YEARS = (2016, 2019, 2022, 2025)
STATES = ("NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT")
SENATE_SEATS = {"NSW": 6, "VIC": 6, "QLD": 6, "WA": 6, "SA": 6, "TAS": 6, "ACT": 2, "NT": 2}
# Federal redistributions that took effect at each election (AEC determinations). Elsewhere the
# previous result on the same boundaries is the prior; in NT 2025 the AEC swings differ from the 2022
# result by up to 0.7 points (tests document it), so NT also uses the actual 2022 result.
REDISTRIBUTED = {2019: ("VIC", "ACT", "SA", "TAS", "QLD", "NT"), 2022: ("VIC", "WA"), 2025: ("NSW", "VIC", "WA")}
_PARTY_GROUP = {"ALP": "ALP", "LP": "LIB", "LNP": "LIB", "CLP": "LIB", "NP": "NAT", "ON": "ONP",
                "GRN": "GRN", "GVIC": "GRN", "IND": "IND", "KAP": "RMIN", "XEN": "IND"}


def data_dir(repo_root, year: int) -> Path:
    return Path(repo_root) / "data" / "federal" / "aec" / str(year)


@lru_cache(maxsize=None)
def _read(repo_root: str, year: int, name: str) -> pd.DataFrame:
    return pd.read_csv(data_dir(repo_root, year) / f"{name}.csv", skiprows=1, keep_default_na=False,
                       na_values=[""], low_memory=False)


def read(repo_root, year: int, name: str) -> pd.DataFrame:
    return _read(str(Path(repo_root).resolve()), year, name).copy()


def party_group(ab, name) -> str:
    """Engine group for an AEC party abbreviation and name (LNP and CLP count as LIB)."""
    ab = "" if ab is None or (isinstance(ab, float) and ab != ab) else str(ab).strip()
    if ab in _PARTY_GROUP:
        return _PARTY_GROUP[ab]
    return group_of(name) if isinstance(name, str) and name.strip() else "IND"


def first_prefs(repo_root, year: int) -> pd.DataFrame:
    """One row per House candidate: state, division, party, group, family, votes, share (%), swing (pts), elected."""
    d = read(repo_root, year, "HouseFirstPrefsByCandidateByVoteTypeDownload")
    d = d[d.Surname.astype(str).str.upper() != "INFORMAL"].copy()
    d["group"] = [party_group(a, n) for a, n in zip(d.PartyAb, d.PartyNm)]
    d["family"] = d.group.map(FAMILY_OF)
    d["votes"] = d.TotalVotes.astype(float)
    d["share"] = 100 * d.votes / d.groupby("DivisionID").votes.transform("sum")
    d["swing"] = pd.to_numeric(d.Swing, errors="coerce")
    d["elected"] = d.Elected.astype(str).str.upper().eq("Y")
    return d[["StateAb", "DivisionID", "DivisionNm", "CandidateID", "Surname", "GivenNm", "BallotPosition",
              "PartyAb", "PartyNm", "group", "family", "votes", "share", "swing", "elected"]].reset_index(drop=True)


def final_pairs(repo_root, year: int) -> pd.DataFrame:
    """Per division: the AEC two-candidate count (winner first) with 2CP share (%)."""
    t = read(repo_root, year, "HouseTcpByCandidateByVoteTypeDownload")
    t["votes"] = t.TotalVotes.astype(float)
    t["group"] = [party_group(a, n) for a, n in zip(t.PartyAb, t.PartyNm)]
    t = t.sort_values(["DivisionID", "votes"], ascending=[True, False])
    rows = []
    for did, g in t.groupby("DivisionID", sort=True):
        w, l = g.iloc[0], g.iloc[1]
        rows.append({"StateAb": w.StateAb, "DivisionID": did, "DivisionNm": w.DivisionNm,
                     "winner_id": int(w.CandidateID), "runner_id": int(l.CandidateID),
                     "winner_group": w.group, "runner_group": l.group, "winner_party": w.PartyAb,
                     "winner_2cp": 100 * w.votes / (w.votes + l.votes), "tcp_total": w.votes + l.votes})
    return pd.DataFrame(rows)


def tpp(repo_root, year: int) -> pd.DataFrame:
    """Per division: ALP two-party-preferred (%), swing, and the notional previous ALP TPP."""
    t = read(repo_root, year, "HouseTppByDivisionDownload")
    alp = [c for c in t.columns if c.startswith("Australian Labor Party") and "Percentage" in c][0]
    out = t[["StateAb", "DivisionID", "DivisionNm"]].copy()
    out["alp_tpp"] = t[alp].astype(float)
    # The AEC swing is towards whichever party's columns come first in the file (Coalition first in
    # 2019 and 2022, Labor first in 2025), so turn it into a swing to Labor.
    coal = [c for c in t.columns if c.startswith("Liberal/National Coalition") and "Percentage" in c][0]
    sign = 1.0 if list(t.columns).index(alp) < list(t.columns).index(coal) else -1.0
    out["swing"] = sign * t.Swing.astype(float)
    out["prior_alp_tpp"] = out.alp_tpp - out.swing
    return out


def notional_prior(repo_root, year: int, by: str = "group") -> pd.DataFrame:
    """Notional previous-election first-preference shares (%) on ``year``'s boundaries, by group or family.

    Columns: DivisionID, DivisionNm, StateAb, one column per group (or family), and ``departed`` (parties
    that stood last time but not this time). Rows sum to 100 within rounding of the AEC swing figures.
    """
    fp = first_prefs(repo_root, year)
    fp["prior"] = (fp.share - fp.swing.fillna(fp.share)).clip(lower=0)
    wide = fp.pivot_table(index=["DivisionID", "DivisionNm", "StateAb"], columns=by, values="prior",
                          aggfunc="sum", fill_value=0.0)
    wide["departed"] = (100 - wide.sum(axis=1)).clip(lower=0)
    return wide.reset_index()


def prior_shares(repo_root, year: int, previous: int, by: str = "family") -> pd.DataFrame:
    """Previous-election first preferences on ``year``'s boundaries: the actual ``previous`` result where the
    state had no redistribution, otherwise the AEC notional (``notional_prior``). Column ``source`` says which."""
    note = notional_prior(repo_root, year, by=by)
    act = actual_shares(repo_root, previous, by=by).drop(columns=["DivisionID"])
    redis = set(REDISTRIBUTED.get(year, ()))
    keep = note[~note.StateAb.isin(redis)][["DivisionID", "DivisionNm", "StateAb"]]
    same = keep.merge(act, on=["DivisionNm", "StateAb"], how="inner").assign(source="actual")
    same["departed"] = 0.0
    rest = note[~note.DivisionID.isin(same.DivisionID)].assign(source="aec_notional")
    out = pd.concat([same, rest], ignore_index=True).fillna(0.0)
    return out.sort_values("DivisionID").reset_index(drop=True)


def actual_shares(repo_root, year: int, by: str = "group") -> pd.DataFrame:
    """Actual first-preference shares (%) by group (or family) per division."""
    fp = first_prefs(repo_root, year)
    return fp.pivot_table(index=["DivisionID", "DivisionNm", "StateAb"], columns=by, values="share",
                          aggfunc="sum", fill_value=0.0).reset_index()


def members_elected(repo_root, year: int) -> pd.DataFrame:
    m = read(repo_root, year, "HouseMembersElectedDownload")
    m["group"] = [party_group(a, n) for a, n in zip(m.PartyAb, m.PartyNm)]
    return m


def enrolment(repo_root, year: int) -> pd.DataFrame:
    return read(repo_root, year, "GeneralEnrolmentByDivisionDownload")


def senate_group_votes(repo_root, year: int) -> pd.DataFrame:
    """Senate first preferences by state and ballot group (above and below the line together)."""
    s = read(repo_root, year, "SenateFirstPrefsByStateByGroupByVoteTypeDownload")
    s["votes"] = s.TotalVotes.astype(float)
    s["share"] = 100 * s.votes / s.groupby("StateAb").votes.transform("sum")
    s["group"] = [party_group(None, n) for n in s.GroupNm]
    return s[["StateAb", "GroupAb", "GroupNm", "group", "votes", "share"]]


def senators_elected(repo_root, year: int) -> pd.DataFrame:
    s = read(repo_root, year, "SenateSenatorsElectedDownload")
    s["group"] = [party_group(a, n) for a, n in zip(s.get("PartyAb"), s.get("PartyNm"))]
    return s


def transfers(repo_root, year: int) -> pd.DataFrame:
    """Every exclusion in the AEC House distributions of preferences: the excluded candidate's group, the
    continuing candidates' groups and the votes each received, in the layout ``state_flows`` reads.
    Compulsory preferences, so nothing exhausts."""
    d = read(repo_root, year, "HouseDopByDivisionDownload")
    d = d[d.CalculationType == "Transfer Count"].copy()
    d["group"] = [party_group(a, n) for a, n in zip(d.PartyAb, d.PartyNm)]
    d["v"] = d.CalculationValue.astype(float)
    rows = []
    for (did, cnt), g in d[d.CountNumber > 0].groupby(["DivisionID", "CountNumber"], sort=False):
        out = g[g.v < 0]
        if len(out) != 1:
            continue  # bulk exclusions and surplus-free counts with several sources are skipped
        released = -float(out.v.iloc[0])
        for r in g[g.v > 0].itertuples():
            rows.append({"slug": did, "count": int(cnt), "source_group": out.group.iloc[0], "destination_group": r.group,
                         "votes": r.v, "released": released})
    return pd.DataFrame(rows)
