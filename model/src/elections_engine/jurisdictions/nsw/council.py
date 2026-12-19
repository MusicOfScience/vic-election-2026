"""NSW Legislative Council: statewide count of 21 seats (quota formal/22) at group level.

Group-level count. Most ballots are above the line, so a group's surplus stays with its
next candidate: a group with v >= quota fills a seat and keeps v - quota. When no group
has a quota the lowest continuing group is excluded; a share e of its ballots exhausts
(optional preferences between groups) and the rest goes to continuing groups with the
same flow model as the Assembly count (engine groups). When the continuing groups are as
few as the seats left, all of them fill one. Exhaustion e is the pooled exhausted/released
ratio from the NSWEC Council counts of the training years (``lc_count_progress.csv``).

The 2027 forecast turns each Assembly statewide draw into Council family shares with the
average Council/Assembly ratio of 2019 and 2023 for Labor, the Coalition and the Greens;
One Nation keeps its polled share (it stood in few Assembly districts before, so no ratio
exists); Other/Independent takes the rest, split among 2023's minor groups in their 2023
proportions with Dirichlet noise.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ...groups import FAMILY_OF, GROUPS, group_of
from . import results as R

SEATS = 21
YEARS = (2015, 2019, 2023)
_OVERRIDE = (("LIBERAL / ", "LIB"), ("LIBERAL/", "LIB"), ("INFORMED MEDICAL", "RMIN"), ("SMALL BUSINESS", "RMIN"),
             ("NO LAND TAX", "RMIN"), ("OUTDOOR RECREATION", "RMIN"), ("FISHING PARTY", "RMIN"),
             ("MOTORIST", "RMIN"), ("ADVANCE", "RMIN"), ("KEEP SYDNEY OPEN", "LMIN"), ("FLUX", "LMIN"),
             ("SUSTAINABLE AUSTRALIA", "LMIN"))
FAMILIES = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")


def council_group(name: str) -> str:
    """Engine group for a Council group name as printed (assumed placements as in parties.py)."""
    n = str(name or "").upper()
    for key, g in _OVERRIDE:
        if key in n:
            return g
    return group_of(n) if n else "IND"


def family(g: str) -> str:
    f = FAMILY_OF.get(g, "OTH_IND")
    return f if f in FAMILIES else "OTH_IND"


def group_votes(repo_root, year: int) -> pd.DataFrame:
    """One row per group (ungrouped candidates pooled as UG) with votes, engine group and family."""
    g = pd.read_csv(R.data_root(repo_root) / f"history/{year}/lc_group_votes.csv", keep_default_na=False)
    name = g.groupby("group_code").group_name.first()
    v = g.groupby("group_code").total_votes.sum()
    out = pd.DataFrame({"group_code": v.index, "name": name.reindex(v.index).values, "votes": v.values})
    out.loc[out.group_code == "UG", "name"] = "Ungrouped"
    out["group"] = out.name.map(council_group)
    out.loc[out.group_code == "UG", "group"] = "IND"
    out["family"] = out.group.map(family)
    return out


def summary(repo_root, year: int) -> pd.Series:
    return pd.read_csv(R.data_root(repo_root) / f"history/{year}/lc_summary.csv").iloc[0]


def elected(repo_root, year: int) -> pd.Series:
    e = pd.read_csv(R.data_root(repo_root) / f"history/{year}/lc_elected.csv")
    return e.group_code.value_counts()


def exhaustion_rate(repo_root, years) -> float:
    """Pooled share of released ballots that exhausted, over the Council counts of ``years``."""
    ex = rel = 0.0
    for y in years:
        p = pd.read_csv(R.data_root(repo_root) / f"history/{y}/lc_count_progress.csv")
        w = p.pivot_table(index="count", columns="group_code", values="progressive_votes", aggfunc="sum").fillna(0)
        e = w.pop("EXHAUSTED")
        ex += float(e.diff().clip(lower=0).sum())
        rel += float((-w.diff().clip(upper=0)).sum(axis=1).sum())
    return ex / rel


def count(votes: np.ndarray, groups: np.ndarray, L: np.ndarray, e: float, seats: int = SEATS) -> np.ndarray:
    """Seats per group. votes: per group; groups: engine-group index per group."""
    v = votes.astype(float).copy()
    q = np.floor(v.sum() / (seats + 1)) + 1
    won = np.zeros(len(v), int)
    cont = list(range(len(v)))
    left = seats
    while left > 0:
        hit = [i for i in cont if v[i] >= q]
        if hit:
            i = max(hit, key=lambda k: v[k])
            won[i] += 1; v[i] -= q; left -= 1
            continue
        if len(cont) <= left:
            for i in sorted(cont, key=lambda k: -v[k])[:left]:
                won[i] += 1
            break
        s = min(cont, key=lambda k: (v[k], k))
        cont.remove(s)
        if len(cont) == 0:
            break
        W = np.exp(L[groups[s], groups[cont]]); W /= W.sum()
        v[cont] += v[s] * (1 - e) * W
        v[s] = 0.0
    return won


def backtest(repo_root, L_for_year, train=None) -> list[dict]:
    """Feed each year's actual group votes into the count; e from the other years."""
    gi = {g: i for i, g in enumerate(GROUPS)}
    out = []
    for y in YEARS:
        others = tuple(t for t in YEARS if t != y) if train is None else train[y]
        e = exhaustion_rate(repo_root, others)
        gv = group_votes(repo_root, y)
        won = count(gv.votes.to_numpy(), np.array([gi[g] for g in gv.group]), L_for_year(y), e)
        actual = elected(repo_root, y).reindex(gv.group_code).fillna(0).astype(int).to_numpy()
        fam_m = pd.Series(won, index=gv.family).groupby(level=0).sum().reindex(FAMILIES, fill_value=0)
        fam_a = pd.Series(actual, index=gv.family).groupby(level=0).sum().reindex(FAMILIES, fill_value=0)
        wrong = [{"group": gv.name.iloc[k] or gv.group_code.iloc[k], "model": int(won[k]), "actual": int(actual[k])}
                 for k in range(len(won)) if won[k] != actual[k]]
        out.append({"year": y, "train_years": list(others), "exhaustion": round(e, 3),
                    "seats_correct": int(SEATS - np.abs(won - actual).sum() / 2), "differences": wrong,
                    "family_model": fam_m.to_dict(), "family_actual": fam_a.to_dict()})
    return out


def lc_la_ratios(repo_root, years=(2019, 2023)) -> dict:
    """Council share / Assembly share by family, averaged over ``years``."""
    r = {f: [] for f in ("ALP", "LIB_NAT", "GRN")}
    for y in years:
        gv = group_votes(repo_root, y)
        lc = gv.groupby("family").votes.sum() / gv.votes.sum()
        la = R.outcome(repo_root, y)["statewide"]
        for f in r:
            r[f].append(float(lc[f]) / (la[f] / 100))
    return {f: float(np.mean(v)) for f, v in r.items()}


def forecast(repo_root, state_draws: np.ndarray, fams, L: np.ndarray, rng: np.random.Generator,
             concentration: float = 60.0) -> dict:
    """2027 Council seats from Assembly statewide draws (fractions over ``fams``)."""
    gi = {g: i for i, g in enumerate(GROUPS)}
    ratio = lc_la_ratios(repo_root)
    e = exhaustion_rate(repo_root, YEARS)
    gv = group_votes(repo_root, 2023)
    minors = gv[gv.family == "OTH_IND"].reset_index(drop=True)
    p_minor = (minors.votes / minors.votes.sum()).to_numpy()
    rows = [("ALP", "LABOR", "ALP"), ("LIB_NAT", "LIBERAL / THE NATIONALS", "LIB"), ("ONP", "ONE NATION", "ONP"),
            ("GRN", "THE GREENS", "GRN")]
    names = [r[1] for r in rows] + list(minors.name.replace("", np.nan).fillna("Group " + minors.group_code))
    groups = np.array([gi[r[2]] for r in rows] + [gi[g] for g in minors.group])
    fam_idx = {f: list(fams).index(f) for f in FAMILIES}
    seats = np.zeros((len(state_draws), len(names)), int)
    shares = np.zeros((len(state_draws), len(names)))
    for s, st in enumerate(state_draws):
        major = [st[fam_idx["ALP"]] * ratio["ALP"], st[fam_idx["LIB_NAT"]] * ratio["LIB_NAT"],
                 st[fam_idx["ONP"]], st[fam_idx["GRN"]] * ratio["GRN"]]
        other = max(1.0 - sum(major), 0.02)
        split = rng.dirichlet(np.maximum(p_minor * concentration, 0.05))
        v = np.concatenate([major, other * split])
        v = v / v.sum()
        shares[s] = v
        seats[s] = count(v * 4.7e6, groups, L, e)
    fam_of_row = [r[0] for r in rows] + ["OTH_IND"] * len(minors)
    fam_seats = {f: seats[:, [k for k, x in enumerate(fam_of_row) if x == f]].sum(axis=1) for f in FAMILIES}
    return {"names": names, "families": fam_of_row, "seats": seats, "shares": shares, "family_seats": fam_seats,
            "exhaustion": e, "ratios": ratio}


CONTINUING_2023 = {"ALP": 8, "LIB_NAT": 7, "GRN": 2, "ONP": 1, "OTH_IND": 3}   # elected March 2023, terms to 2031
