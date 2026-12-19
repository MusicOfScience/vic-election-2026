"""NSWEC Legislative Assembly results for 2015, 2019 and 2023.

Source files live in ``data/nsw/history/<year>/`` (see ``data/nsw/SOURCES.md``):
the full distribution of preferences for every district, district turnout and
the statewide party totals. Everything here is read-only and derived from those
files; nothing is fitted.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...groups import FAMILY_OF
from .parties import nsw_group

YEARS = (2015, 2019, 2023)
ELECTION_DATE = {2015: "2015-03-28", 2019: "2019-03-23", 2023: "2023-03-25", 2027: "2027-03-13"}
FAMILIES = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")
EXHAUSTED = "EXHAUSTED"


def data_root(repo_root: Path | str) -> Path:
    root = Path(repo_root).resolve()
    if (root / "data/nsw").exists():
        return root / "data/nsw"
    return root.parent / "data/nsw"   # called with the model directory


def distribution(repo_root, year: int) -> pd.DataFrame:
    d = pd.read_csv(data_root(repo_root) / f"history/{year}/la_distribution_of_preferences.csv",
                    keep_default_na=False, dtype={"party": str, "status": str})
    real = d.candidate != EXHAUSTED
    d["group"] = ""
    d.loc[real, "group"] = d.loc[real, "party"].map(nsw_group)
    d["family"] = d.group.map(lambda g: FAMILY_OF.get(g, ""))
    return d


def turnout(repo_root, year: int) -> pd.DataFrame:
    return pd.read_csv(data_root(repo_root) / f"history/{year}/la_turnout.csv")


def candidates(repo_root, year: int) -> pd.DataFrame:
    """One row per candidate: first preferences, share, group and family."""
    d = distribution(repo_root, year)
    c = d[(d["count"] == 1) & (d.candidate != EXHAUSTED)].loc[:, ["district", "slug", "candidate", "party", "group", "family", "distributed"]]
    c = c.rename(columns={"distributed": "first_preference_votes"})
    formal = turnout(repo_root, year).set_index("slug").formal_votes
    c["formal_votes"] = c.slug.map(formal)
    c["share"] = c.first_preference_votes / c.formal_votes
    return c.reset_index(drop=True)


def final_pairs(repo_root, year: int) -> pd.DataFrame:
    """Final two candidates, their votes, the winner and ballots exhausted by the end of the count."""
    d = distribution(repo_root, year)
    rows = []
    for slug, g in d.groupby("slug", sort=True):
        last = g[g["count"] == g["count"].max()]
        cont = last[last.candidate != EXHAUSTED].sort_values("progressive", ascending=False)
        ex = last[last.candidate == EXHAUSTED].progressive.sum()
        a, b = cont.iloc[0], cont.iloc[1]
        rows.append({"district": a.district, "slug": slug, "winner": a.candidate, "winner_party": a.party, "winner_group": a.group,
                     "winner_family": a.family, "runner_up": b.candidate, "runner_up_party": b.party, "runner_up_group": b.group,
                     "runner_up_family": b.family, "winner_votes": int(a.progressive), "runner_up_votes": int(b.progressive),
                     "exhausted_votes": int(ex), "elected_flag_ok": a.status == "ELECTED"})
    out = pd.DataFrame(rows)
    out["winner_tcp_pct"] = out.winner_votes / (out.winner_votes + out.runner_up_votes) * 100
    return out


def family_primaries(repo_root, year: int) -> pd.DataFrame:
    c = candidates(repo_root, year)
    c["family"] = c.family.where(c.family.isin(FAMILIES), "OTH_IND")
    t = c.pivot_table(index="slug", columns="family", values="first_preference_votes", aggfunc="sum").fillna(0)
    for f in FAMILIES:
        if f not in t:
            t[f] = 0.0
    return t.loc[:, list(FAMILIES)].div(t.sum(axis=1), axis=0)


def transfers(repo_root, year: int) -> pd.DataFrame:
    """Every exclusion: who was excluded, the votes released, where they went and how many exhausted.

    One row per (district, count, destination). ``share`` is the destination's share of
    the released votes, so exhaustion and flows to each continuing group can be studied
    by source group and by which groups were still in the count. Rows come from
    single-candidate exclusions only (every exclusion in 2015-2023 was single).
    """
    d = distribution(repo_root, year)
    rows = []
    for slug, g in d.groupby("slug", sort=True):
        prev = None
        for k, cur in g.groupby("count", sort=True):
            cur_c = cur[cur.candidate != EXHAUSTED]
            if prev is not None:
                excluded = prev[~prev.candidate.isin(cur_c.candidate)]
                if len(excluded) == 1:
                    src = excluded.iloc[0]
                    released = int(src.progressive)
                    continuing = ";".join(sorted(cur_c.group))
                    for r in cur.itertuples():
                        rows.append({"slug": slug, "count": k, "source": src.candidate, "source_party": src.party,
                                     "source_group": src.group, "destination": r.candidate,
                                     "destination_group": r.group if r.candidate != EXHAUSTED else EXHAUSTED,
                                     "votes": int(r.distributed), "released": released,
                                     "share": r.distributed / released if released else np.nan,
                                     "continuing_groups": continuing, "continuing_n": len(cur_c)})
            prev = cur_c
    return pd.DataFrame(rows)


def outcome(repo_root, year: int) -> dict:
    """Scoring outcome in the same shape as the VIC loader's ``outcome``."""
    prim = family_primaries(repo_root, year)
    fp = final_pairs(repo_root, year).set_index("slug")
    fam = lambda f: f if f in FAMILIES else "OTH_IND"
    winners = {s: fam(r.winner_family) for s, r in fp.iterrows()}
    pairs = {s: (frozenset({fam(r.winner_family), fam(r.runner_up_family)}), fam(r.winner_family), r.winner_tcp_pct, fam(r.runner_up_family))
             for s, r in fp.iterrows()}
    t = turnout(repo_root, year).set_index("slug").formal_votes
    votes = t.to_dict()
    state = (prim.mul(t, axis=0).sum() / t.sum()).loc[list(FAMILIES)].to_numpy() * 100
    return {"primaries": prim, "winners": winners, "pairs": pairs, "statewide": dict(zip(FAMILIES, state)), "formal": votes}
