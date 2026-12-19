"""Preference flows as a one-dimensional spatial choice model.

Each group g has a position x_g and an appeal a_g.  A ballot leaving source s
goes to continuing contender c with probability proportional to
    w_s(c) = exp(a_c - |x_s - x_c| / tau)
(Luce's choice axiom), so one fitted set of numbers answers every exclusion
order and every final pair.  The parameters are fitted only to Australian
Electoral Commission flow tables for the state being forecast, from the most
recent federal election *before* that state election (see the jurisdiction
rules file).
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from .groups import GROUPS, group_of

PRIOR_POSITION = {"VS": -2.6, "GRN": -2.0, "LMIN": -0.8, "ALP": -1.0, "IND": 0.0,
                  "LIB": 1.0, "NAT": 1.3, "RMIN": 2.0, "ONP": 2.4}


def _read(path: Path) -> tuple[list[str], list[list[str]]]:
    rows = list(csv.reader(path.open()))
    header, body = rows[0], rows[1:]
    width = len(header)
    fixed = []
    for row in body:
        if len(row) > width:  # unquoted commas inside a party name
            extra = len(row) - width
            row = [",".join(row[: extra + 1])] + row[extra + 1:]
        fixed.append(row)
    return header, fixed


def _pct_columns(header: list[str]) -> dict[str, int]:
    out = {}
    for i, name in enumerate(header):
        if name.strip().endswith("%"):
            out[group_of(name.replace("%", "").strip())] = i
    return out


def pairwise_observations(flow_dir: Path, year: int, state: str = "vic") -> list[tuple[str, str, str, float, float]]:
    """(source, a, b, share_to_a_given_a_or_b, weight) from TPP and two-way TCP rows."""
    obs = []
    tpp_header, tpp = _read(flow_dir / f"{year}_tpp_{state}.csv")
    cols = _pct_columns(tpp_header)
    for row in tpp:
        label = row[0].strip()
        if label.upper() in {"FIRST PREFERENCES", "TOTAL"}:
            continue
        s = group_of(label)
        if s in {"ALP", "LIB", "NAT"}:
            continue
        alp = float(row[cols["ALP"]])
        coal = float(row[cols["LIB"]]) if "LIB" in cols else 100 - alp
        votes = sum(float(x) for i, x in enumerate(row[1:], 1) if not tpp_header[i].strip().endswith("%"))
        if alp + coal > 0:
            obs.append((s, "ALP", "LIB", alp / (alp + coal), votes))
    tcp_header, tcp = _read(flow_dir / f"{year}_tcp_{state}.csv")
    cols = _pct_columns(tcp_header)
    for row in tcp:
        label = row[0].strip()
        if label.upper() in {"FIRST PREFERENCES", "TOTAL"}:
            continue
        s = group_of(label)
        shares = {g: float(row[i]) for g, i in cols.items() if g != s}
        votes = sum(float(row[i - 1]) for i in cols.values())
        # Use the two dominant destinations when they carry >=90% of the parcel:
        # that is the closest the aggregate table comes to a single final pair.
        top = sorted(shares.items(), key=lambda kv: -kv[1])[:2]
        if len(top) == 2 and top[0][1] + top[1][1] >= 90 and {top[0][0], top[1][0]} != {"ALP", "LIB"}:
            (a, pa), (b, pb) = top
            obs.append((s, a, b, pa / (pa + pb), votes))
    return obs


def fit_spatial_flows(flow_dir: str | Path, year: int, ridge: float = 4.0, state: str = "vic") -> dict:
    """Fit positions, appeals and tau by weighted least squares on flow logits."""
    flow_dir = Path(flow_dir)
    obs = pairwise_observations(flow_dir, year, state)
    idx = {g: i for i, g in enumerate(GROUPS)}
    x0 = np.array([PRIOR_POSITION[g] for g in GROUPS])
    theta = np.concatenate([x0, np.zeros(len(GROUPS)), [np.log(0.9)]])
    w = np.array([np.log1p(o[4]) for o in obs])

    def unpack(t):
        return t[: len(GROUPS)], t[len(GROUPS): 2 * len(GROUPS)], np.exp(t[-1])

    def loss(t):
        x, a, tau = unpack(t)
        res = []
        for s, ga, gb, share, _ in obs:
            share = min(max(share, 0.01), 0.99)
            pred = (a[idx[ga]] - abs(x[idx[s]] - x[idx[ga]]) / tau) - (a[idx[gb]] - abs(x[idx[s]] - x[idx[gb]]) / tau)
            res.append(pred - np.log(share / (1 - share)))
        res = np.asarray(res)
        reg = ridge * (np.sum((x - x0) ** 2) * 0.05 + np.sum(a ** 2) * 0.5)
        return float(np.sum(w * res ** 2) / w.sum() + reg / len(obs))

    # Derivative-free coordinate search: tiny problem, no SciPy dependency.
    step = np.full_like(theta, 0.25)
    best = loss(theta)
    for _ in range(400):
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
    # Anchor: ALP at -1 and LIB at +1 (positions are identified only up to shift/scale with tau).
    return {"year": year, "positions": dict(zip(GROUPS, x.round(4).tolist())), "appeal": dict(zip(GROUPS, a.round(4).tolist())),
            "tau": float(tau), "observations": len(obs), "loss": best}


def affinity_matrix(params: dict) -> np.ndarray:
    """log-affinity L[s, c]; a ballot from s prefers c with weight exp(L[s, c])."""
    x = np.array([params["positions"][g] for g in GROUPS])
    a = np.array([params["appeal"][g] for g in GROUPS])
    L = a[None, :] - np.abs(x[:, None] - x[None, :]) / params["tau"]
    np.fill_diagonal(L, 0.0)  # within-group transfers (independent to independent) use the same scale
    return L


def conditional(params: dict, source: str, a: str, b: str) -> float:
    L = affinity_matrix(params); i = {g: k for k, g in enumerate(GROUPS)}
    da, db = L[i[source], i[a]], L[i[source], i[b]]
    return float(np.exp(da) / (np.exp(da) + np.exp(db)))
