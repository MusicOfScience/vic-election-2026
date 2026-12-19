"""Spatial calibration from historical cycles (statewide vote set to actual).

For each cycle the residual between observed district primaries and the
swing model's prediction is split into a region component and a within-region
district component, per family, in log-ratio units.  The incumbency term is
the mean residual gap between seats a family held and seats it did not.
Nothing here reads the cycle being forecast.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .simulate import local_pattern


def residuals(cyc, cfg) -> pd.DataFrame:
    fam = list(cyc.families)
    d = cyc.districts.reset_index(drop=True)
    actual_state = np.array([cyc.outcome["statewide"][f] for f in fam]) / 100
    lp = local_pattern(cyc, cfg)
    pred = np.exp(np.log(actual_state) + lp); pred /= pred.sum(1, keepdims=True)
    Y = cyc.outcome["primaries"].reindex(d.district_id).loc[:, fam].to_numpy(float)
    R = np.log(np.clip(Y, 2e-3, None)) - np.log(np.clip(pred, 2e-3, None))
    R = R - R.mean(axis=1, keepdims=True)
    out = pd.DataFrame(R, columns=fam)
    out["region"] = d.region_name.values; out["incumbent"] = d.incumbent.values; out["year"] = cyc.year
    return out


def fit_spatial(frames: list[pd.DataFrame], families) -> dict:
    allr = pd.concat(frames, ignore_index=True)
    inc = {}
    for f in ("ALP", "LIB_NAT", "GRN"):
        if f in allr:
            held = allr.loc[allr.incumbent.eq(f), f]; other = allr.loc[~allr.incumbent.eq(f), f]
            inc[f] = float(held.mean() - other.mean()) / 2 if len(held) and len(other) else 0.0
    # remove incumbency before measuring noise
    for f, b in inc.items():
        allr.loc[allr.incumbent.eq(f), f] -= b
        allr.loc[~allr.incumbent.eq(f), f] += b
    region_sd, district_sd = {}, {}
    for f in families:
        if f not in allr:
            continue
        sub = allr.loc[allr.region.ne("unmatched")]
        reg = sub.groupby(["year", "region"])[f].mean()
        within = sub[f] - sub.groupby(["year", "region"])[f].transform("mean")
        region_sd[f] = float(reg.std()); district_sd[f] = float(within.std())
    return {"incumbency": inc, "region_sd": region_sd, "district_sd": district_sd}
