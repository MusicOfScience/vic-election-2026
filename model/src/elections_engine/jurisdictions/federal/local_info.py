"""State polls and seat polls (including MRP seat estimates) as local information for the House model.

Both enter as shifts to the division local pattern (``lp_adj_<family>`` columns, which
``simulate.local_pattern`` adds), shrunk towards zero by precision weighting so that no weight is
tuned on a backtest result:

* state: the state polls' deviation from the national polls at the cutoff, minus the deviation the
  previous result already implies, in log-ratio units. Weight tau^2 / (tau^2 + se^2), with tau the
  fitted state (region) spread and se from the polls' effective sample size plus a 2-point house floor.
* seat: the seat polls' deviation from the national polls, minus what the model already expects for
  the division (previous result plus state shift). Weight with tau the fitted division spread and a
  3-point floor, since seat polls miss by more than their sample size implies. MRP rows and rows with no
  printed sample count as 400 respondents in the seat.

The shifts are centred per family across divisions (enrolment-weighted), so the national vote stays
where the national polls put it. Where a seat poll gives independents, the independent candidates'
weight within Other/Independent moves towards it with the same weight.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import cycles as C

COLS = {"ALP": "alp", "LIB_NAT": "lnp", "GRN": "grn", "ONP": "onp"}
STATE_HALF_LIFE, STATE_WINDOW = 90, 365
SEAT_WINDOW = 120
STATE_FLOOR_PTS, SEAT_FLOOR_PTS = 2.0, 3.0
MRP_N = 400.0


def _oth(df: pd.DataFrame) -> pd.Series:
    return df.get("ind", pd.Series(0, index=df.index)).fillna(0) + df.get("oth", pd.Series(0, index=df.index)).fillna(0)


def _family_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({f: df[c] for f, c in COLS.items()}, index=df.index)
    out["OTH_IND"] = _oth(df)
    return out


def national_reference(repo_root, cycle: int, cutoff: date, half_life: float = 21.0) -> pd.Series:
    """Recency-weighted national poll average (fractions) at the cutoff, no house effects."""
    p = C.load_polls(repo_root, cycle, cutoff)
    age = (pd.Timestamp(cutoff) - p.date).dt.days.to_numpy(float)
    w = np.minimum(p.n.to_numpy(float), 2500) * 0.5 ** (age / half_life)
    return pd.Series(np.average(p[list(C.FAMILIES)].to_numpy(float), axis=0, weights=w) / 100, index=list(C.FAMILIES))


def _prior_by_state(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    w = d.enrolled_electors.astype(float)
    fam = list(C.FAMILIES)
    st = d.groupby("region_name").apply(lambda g: pd.Series(np.average(g[fam], axis=0, weights=g.enrolled_electors), index=fam),
                                        include_groups=False)
    nat = pd.Series(np.average(d[fam], axis=0, weights=w), index=fam)
    return st, nat


def state_shifts(repo_root, cycle: int, cutoff: date, d: pd.DataFrame, region_sd: dict) -> pd.DataFrame:
    path = Path(repo_root) / f"data/federal/polls/federal_{cycle}_state_polls.csv"
    fam = list(C.FAMILIES)
    out = pd.DataFrame(0.0, index=sorted(d.region_name.unique()), columns=fam)
    if not path.exists() or path.stat().st_size < 5:
        return out
    sp = pd.read_csv(path)
    sp["date"] = pd.to_datetime(sp.fieldwork_end)
    sp = sp[(sp.date < pd.Timestamp(cutoff)) & (sp.date >= pd.Timestamp(cutoff) - pd.Timedelta(days=STATE_WINDOW))]
    if sp.empty:
        return out
    nat = national_reference(repo_root, cycle, cutoff)
    pst, pnat = _prior_by_state(d)
    for st, g in sp.groupby("state"):
        if st not in out.index:
            continue
        ff = _family_frame(g)
        n = g.sample_size.fillna(600).clip(upper=2000).to_numpy(float)
        age = (pd.Timestamp(cutoff) - g.date).dt.days.to_numpy(float)
        w = n * 0.5 ** (age / STATE_HALF_LIFE)
        n_eff = float(w.sum() / max(w.max(), 1e-9) * np.average(n, weights=w)) / 2   # design effect 2
        for f in fam:
            vals = ff[f]
            ok = vals.notna() & (vals > 0)
            if not ok.any():
                continue
            s = float(np.average(vals[ok], weights=w[ok.to_numpy()]) / 100)
            raw = np.log(s / nat[f]) - np.log(pst.loc[st, f] / pnat[f])
            se2 = (1 - s) / (s * n_eff) + (STATE_FLOOR_PTS / 100 / s) ** 2
            tau2 = float(region_sd.get(f, 0.1)) ** 2
            out.loc[st, f] = raw * tau2 / (tau2 + se2)
    return out


def seat_poll_table(repo_root, cycle: int, cutoff: date) -> pd.DataFrame:
    path = Path(repo_root) / f"data/federal/polls/federal_{cycle}_seat_polls.csv"
    if not path.exists() or path.stat().st_size < 5:
        return pd.DataFrame()
    sp = pd.read_csv(path)
    sp["date"] = pd.to_datetime(sp.fieldwork_end)
    sp = sp[(sp.date < pd.Timestamp(cutoff)) & (sp.date >= pd.Timestamp(cutoff) - pd.Timedelta(days=SEAT_WINDOW))]
    # latest row per pollster and division
    sp = sp.sort_values("date").groupby(["division", "pollster"]).tail(1)
    seat_n = sp.sample_size.where(~sp.mrp.astype(bool) & sp.sample_size.notna() & (sp.sample_size < 3000), MRP_N)
    return sp.assign(n_eff=seat_n.astype(float))


def apply(repo_root, cyc, cfg_spatial: dict, cycle: int | None = None):
    """Return a copy of ``cyc`` with ``lp_adj_*`` columns and seat-poll ballot weights, plus a summary."""
    import dataclasses
    from ...simulate import local_pattern
    cycle = cycle or cyc.year
    cutoff = cyc.cutoff
    d = cyc.districts.copy().reset_index(drop=True)
    fam = list(C.FAMILIES)
    rs = state_shifts(repo_root, cycle, cutoff, d, cfg_spatial.get("region_sd", {}))
    adj = rs.reindex(d.region_name).to_numpy(dtype=float).copy()
    lp = local_pattern(cyc, {"spatial": cfg_spatial})
    nat = national_reference(repo_root, cycle, cutoff)
    sp = seat_poll_table(repo_root, cycle, cutoff)
    ballot = cyc.ballot.copy()
    seat_rows = 0
    if len(sp):
        dsd = cfg_spatial.get("district_sd", {})
        name_to_k = {n: k for k, n in enumerate(d.district_name)}
        for div, g in sp.groupby("division"):
            if div not in name_to_k:
                continue
            k = name_to_k[div]
            ff = _family_frame(g)
            wn = g.n_eff.to_numpy(float)
            n_eff = float(wn.sum())
            for j, f in enumerate(fam):
                vals = ff[f]
                ok = (vals.notna() & (vals > 0)).to_numpy()
                if not ok.any():
                    continue
                p = float(np.average(vals[ok], weights=wn[ok]) / 100)
                expected = lp[k, j] + adj[k, j]
                raw = np.log(p / nat[f]) - expected
                se2 = (1 - p) / (p * n_eff) + (SEAT_FLOOR_PTS / 100 / p) ** 2
                tau2 = float(dsd.get(f, 0.2)) ** 2
                w = tau2 / (tau2 + se2)
                adj[k, j] += raw * w
                if f == "OTH_IND":
                    _reweight_independents(ballot, d.district_id.iloc[k], g, w)
            seat_rows += len(g)
    weights = d.enrolled_electors.to_numpy(float)
    adj = adj - np.average(adj, axis=0, weights=weights)[None, :]
    for j, f in enumerate(fam):
        d[f"lp_adj_{f}"] = adj[:, j]
    summary = {"state_shifts": rs.round(3).to_dict("index"), "seat_polls_used": int(seat_rows),
               "divisions_with_seat_polls": int(sp.division.nunique()) if len(sp) else 0}
    return dataclasses.replace(cyc, districts=d, ballot=ballot), summary


def _reweight_independents(ballot: pd.DataFrame, did, polls: pd.DataFrame, w: float) -> None:
    """Move the independents' share of the Other/Independent weight in division ``did`` towards the seat polls'
    independent share of Other/Independent. Where a poll prints no separate independent figure, the polled
    Other/Independent total above the minor parties' current weights is taken as the independents' share."""
    m = (ballot.district_id == did) & (ballot.family == "OTH_IND")
    if not m.any():
        return
    ind = m & (ballot.group == "IND")
    if not ind.any() or (~ind & m).sum() == 0:
        return
    tot = ballot.loc[m, "weight"].sum()
    cur = ballot.loc[ind, "weight"].sum() / tot
    oth_total = float((_oth(polls)).mean()) / 100
    ind_col = polls.get("ind")
    if ind_col is not None and ind_col.notna().any():
        target = float(ind_col.dropna().mean()) / 100 / max(oth_total, 1e-6)
    else:
        minors = float(ballot.loc[m & ~ind, "weight"].sum())   # prior shares of the minor parties
        target = max(oth_total - minors, 0.0) / max(oth_total, 1e-6)
    target = float(np.clip(target, 0.0, 0.98))
    share = (1 - w) * cur + w * target
    ballot.loc[ind, "weight"] = ballot.loc[ind, "weight"] / ballot.loc[ind, "weight"].sum() * share * tot
    ballot.loc[m & ~ind, "weight"] = ballot.loc[m & ~ind, "weight"] / ballot.loc[m & ~ind, "weight"].sum() * (1 - share) * tot
