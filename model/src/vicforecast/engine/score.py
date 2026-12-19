"""Scores for one simulated cycle against its outcome (scoring only)."""
from __future__ import annotations

import numpy as np

from .cycles import Cycle
from .simulate import Result


def score(cyc: Cycle, res: Result) -> dict:
    out = cyc.outcome
    fam = list(res.families)
    ids = res.district_ids
    Y = out["primaries"].reindex(ids).loc[:, fam].to_numpy(float)
    W = np.array([fam.index(out["winners"][i]) if out["winners"].get(i) in fam else fam.index("OTH_IND") for i in ids])
    win = np.clip(res.win, 1e-4, 1); win = win / win.sum(axis=1, keepdims=True)
    onehot = np.eye(len(fam))[W]
    actual_state = np.array([out["statewide"][f] for f in fam]) / 100
    lo10, hi90 = np.quantile(res.state_draws, [.1, .9], axis=0)
    lo05, hi95 = np.quantile(res.state_draws, [.05, .95], axis=0)
    seats_actual = np.bincount(W, minlength=len(fam))
    s_lo, s_hi = np.quantile(res.chamber, [.1, .9], axis=0)
    # final pair and 2CP
    pair_hits, pair_n, tcp_err = 0, 0, []
    for k, did in enumerate(ids):
        actual = out["pairs"].get(did)
        if not actual:
            continue
        aset, a_fam, a_pct, _ = actual
        if not set(aset) <= set(fam):
            continue
        key = frozenset(fam.index(x) for x in aset)
        pair_n += 1
        counts = res.pair_counts[k]
        modal = max(counts, key=lambda kk: counts[kk][0])
        pair_hits += int(modal == key)
        if key in counts and len(key) == 2:
            n, tsum = counts[key]
            first = min(key)
            mean_first = tsum / n * 100
            pred_a = mean_first if fam.index(a_fam) == first else 100 - mean_first
            tcp_err.append(pred_a - a_pct)
    tcp_err = np.asarray(tcp_err)
    return {
        "statewide_error_pp": {f: round(float((res.state_centre[j] - actual_state[j]) * 100), 2) for j, f in enumerate(fam)},
        "statewide_in_80": {f: bool(lo10[j] <= actual_state[j] <= hi90[j]) for j, f in enumerate(fam)},
        "statewide_in_90": {f: bool(lo05[j] <= actual_state[j] <= hi95[j]) for j, f in enumerate(fam)},
        "district_primary_mae": round(float(np.abs(res.primary - Y).mean() * 100), 2),
        "winner_accuracy": round(float((res.win.argmax(1) == W).mean()), 4),
        "brier": round(float(((win - onehot) ** 2).sum(1).mean()), 4),
        "log_loss": round(float(-np.log(win[np.arange(len(W)), W]).mean()), 4),
        "final_pair_accuracy": round(pair_hits / pair_n, 4) if pair_n else None,
        "final_pairs_scored": pair_n,
        "tcp_mae": round(float(np.abs(tcp_err).mean()), 2) if len(tcp_err) else None,
        "tcp_scored": int(len(tcp_err)),
        "seats_mean": {f: round(float(res.chamber[:, j].mean()), 1) for j, f in enumerate(fam)},
        "seats_actual": {f: int(seats_actual[j]) for j, f in enumerate(fam)},
        "seats_in_80": {f: bool(s_lo[j] <= seats_actual[j] <= s_hi[j]) for j, f in enumerate(fam)},
    }
