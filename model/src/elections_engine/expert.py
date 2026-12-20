"""Expert seat-level inputs: a published MRP blended into district win probabilities.

An MRP (multilevel regression and post-stratification) gives, for each district, a projected
winner and its chance of winning. To blend it with the model it is turned into a full probability
vector: the projected party gets the MRP's chance, and the remainder is shared among the other
parties in proportion to the model's own probabilities for them.

Weight. On VIC 2026 (YouGov "Megapoll" MRP published 26 November, two days before polling day,
scored against the engine's S3 eve run) the MRP beat the model on every measure, and the log loss
was lowest at a weight of 0.9 (0.9 to 1.0 in every leave-one-region-out fold). That is one MRP at
one election, so the weight used is 0.7, which keeps most of the gain (log loss 0.646 against 0.632
at the best weight and 0.832 for the model alone) without betting everything on one result.

Betting markets and psephologists' seat ratings are not blended: there is no history of them in
this repo to score, so no weight can be set from evidence.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

MRP_WEIGHT = 0.7
PARTY_FAMILY = {"Liberal": "LIB_NAT", "National": "LIB_NAT", "Coalition": "LIB_NAT", "Labor": "ALP",
                "Greens": "GRN", "One Nation": "ONP", "Independent": "OTH_IND", "Other": "OTH_IND"}
VIC_MRP = "data/shared/expert/vic2026_yougov_mrp.csv"
VIC_S3 = "model/data/engine_v2/staged_run/2026_S3_district_win.csv"
VIC_RESULTS = "model/data/validation/postelection-2026/vec_2026_assembly_results.csv"
VIC_WINNER_FAMILY = {"Liberal": "LIB_NAT", "The Nationals": "LIB_NAT", "Australian Labor Party": "ALP",
                     "The Greens": "GRN", "One Nation Victoria": "ONP"}


def mrp_matrix(projected: list[str], chance: np.ndarray, model: np.ndarray, families: list[str]) -> np.ndarray:
    """Districts x families: the projected family gets ``chance``; the rest follows the model's shares."""
    out = np.zeros_like(model, dtype=float)
    for i, (fam, c) in enumerate(zip(projected, chance)):
        j = families.index(fam)
        c = float(np.clip(c, 0.005, 0.995))
        rest = model[i].astype(float).copy()
        rest[j] = 0.0
        rest = rest / rest.sum() if rest.sum() > 0 else (np.arange(len(families)) != j) / (len(families) - 1)
        out[i] = rest * (1 - c)
        out[i, j] = c
    return out


def blend(model: np.ndarray, mrp: np.ndarray, weight: float = MRP_WEIGHT) -> np.ndarray:
    return weight * mrp + (1 - weight) * model


def _scores(Q: np.ndarray, actual: np.ndarray) -> dict:
    Q = np.clip(Q, 1e-3, 1)
    Q = Q / Q.sum(1, keepdims=True)
    k = Q.shape[1]
    return {"winner_accuracy": round(float((Q.argmax(1) == actual).mean()), 4),
            "brier": round(float(((Q - np.eye(k)[actual]) ** 2).sum(1).mean()), 4),
            "log_loss": round(float(-np.log(Q[np.arange(len(actual)), actual]).mean()), 4)}


def vic2026_mrp_test(repo_root) -> dict:
    root = Path(repo_root)
    m = pd.read_csv(root / VIC_MRP)
    s = pd.read_csv(root / VIC_S3)
    r = pd.read_csv(root / VIC_RESULTS)
    r["actual"] = r.elected_party.map(lambda x: VIC_WINNER_FAMILY.get(x, "OTH_IND"))
    d = m.merge(r[["district_name", "district_id", "region_name", "actual"]], left_on="district", right_on="district_name").merge(s, on="district_id")
    fams = ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"]
    P = d.loc[:, fams].to_numpy(float)
    A = np.array([fams.index(a) for a in d.actual])
    M = mrp_matrix([PARTY_FAMILY[p] for p in d.projected_party], d.chance_pct.to_numpy(float) / 100, P, fams)
    grid = np.round(np.arange(0, 1.0001, 0.1), 1)
    by_weight = {str(w): _scores(blend(P, M, w), A) for w in grid}
    # leave-one-region-out choice of weight (finer grid)
    fine = np.round(np.arange(0, 1.0001, 0.05), 2)
    Q = np.zeros_like(P)
    chosen = {}
    for g in sorted(d.region_name.unique()):
        t = (d.region_name == g).to_numpy()
        ll = [_scores(blend(P[~t], M[~t], w), A[~t])["log_loss"] for w in fine]
        w = float(fine[int(np.argmin(ll))])
        chosen[g] = w
        Q[t] = blend(P[t], M[t], w)
    return {"districts": int(len(d)), "model": "VIC 2026 S3 eve run (engine v2)", "mrp": "YouGov Victorian Megapoll, published 26 Nov 2026",
            "model_alone": by_weight["0.0"], "mrp_alone": by_weight["1.0"], "by_weight": by_weight,
            "leave_one_region_out": {"weights": chosen, "held_out": _scores(Q, A)},
            "weight_used": MRP_WEIGHT, "at_weight_used": _scores(blend(P, M, MRP_WEIGHT), A),
            "mrp_projected_seats": {f: int((np.array([PARTY_FAMILY[p] for p in d.projected_party]) == f).sum()) for f in fams},
            "actual_seats": {f: int((A == fams.index(f)).sum()) for f in fams}}


def nsw_mrp(repo_root, path: str = "data/nsw/expert/mrp.csv") -> pd.DataFrame | None:
    """A published NSW seat-level MRP, if one has been added: columns district_id, projected_party,
    chance_pct, source, published. None until then."""
    p = Path(repo_root) / path
    return pd.read_csv(p) if p.exists() else None
