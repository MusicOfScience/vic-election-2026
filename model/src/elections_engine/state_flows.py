"""Preference flows fitted to a state's own distribution-of-preferences counts.

``transfers`` rows (see ``jurisdictions.nsw.results.transfers``) record, for every
single-candidate exclusion, the votes released and where they went, including
ballots that exhausted. Under optional preferential voting the likelihood splits
in two independent parts:

* exhaustion: each released ballot from source group s stops with probability e_s,
  whose maximum-likelihood estimate is the pooled exhausted/released ratio;
* flows: ballots that carry on go to continuing candidate k with probability
  proportional to exp(a_g(k) - |x_s - x_g(k)| / tau) -- the same one-dimensional
  spatial (Luce) model as the federal fit in ``flows.py``, so the two are comparable.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .flows import PRIOR_POSITION
from .groups import GROUPS

EXHAUSTED = "EXHAUSTED"


def exhaustion_rates(transfers: pd.DataFrame, min_released: float = 2000.0) -> dict:
    """Per source group: share of released ballots that exhausted. Thin groups fall back to the pooled rate."""
    ex = transfers[transfers.destination_group == EXHAUSTED]
    pooled = ex.votes.sum() / ex.released.sum()
    by = ex.groupby("source_group").agg(votes=("votes", "sum"), released=("released", "sum"))
    out = {g: float(pooled) for g in GROUPS}
    for g, r in by.iterrows():
        if g in out and r.released >= min_released:
            out[g] = float(r.votes / r.released)
    out["_pooled"] = float(pooled)
    return out


def _observations(transfers: pd.DataFrame):
    idx = {g: i for i, g in enumerate(GROUPS)}
    obs = []
    carry = transfers[transfers.destination_group != EXHAUSTED]
    for (_, _), g in carry.groupby(["slug", "count"], sort=False):
        s = g.source_group.iloc[0]
        if s not in idx or g.votes.sum() <= 0:
            continue
        obs.append((idx[s], np.array([idx[d] for d in g.destination_group]), g.votes.to_numpy(float)))
    return obs


def fit_state_flows(transfers: pd.DataFrame, ridge: float = 4.0, iterations: int = 300) -> dict:
    """Fit positions, appeals and tau to the carried-on (non-exhausted) part of each transfer."""
    obs = _observations(transfers)
    G = len(GROUPS)
    x0 = np.array([PRIOR_POSITION[g] for g in GROUPS])
    theta = np.concatenate([x0, np.zeros(G), [np.log(0.9)]])
    total = sum(v.sum() for _, _, v in obs)

    def unpack(t):
        return t[:G], t[G:2 * G], np.exp(t[-1])

    def loss(t):
        x, a, tau = unpack(t)
        ll = 0.0
        for s, dest, votes in obs:
            u = a[dest] - np.abs(x[s] - x[dest]) / tau
            u = u - u.max()
            ll += float(votes @ (u - np.log(np.exp(u).sum())))
        reg = ridge * (np.sum((x - x0) ** 2) * 0.05 + np.sum(a ** 2) * 0.5)
        return -ll / total + reg / max(len(obs), 1)

    step = np.full_like(theta, 0.25)
    best = loss(theta)
    for _ in range(iterations):
        improved = False
        for k in range(len(theta)):
            for sign in (1, -1):
                trial = theta.copy(); trial[k] += sign * step[k]
                val = loss(trial)
                if val < best:
                    theta, best, improved = trial, val, True
        if not improved:
            step *= 0.5
            if step.max() < 1e-3:
                break
    x, a, tau = unpack(theta)
    return {"positions": dict(zip(GROUPS, x.round(4).tolist())), "appeal": dict(zip(GROUPS, a.round(4).tolist())),
            "tau": float(tau), "observations": len(obs), "loss": best, "source": "state counts"}


def exhaustion_vector(rates: dict) -> np.ndarray:
    return np.array([rates.get(g, rates.get("_pooled", 0.0)) for g in GROUPS])
