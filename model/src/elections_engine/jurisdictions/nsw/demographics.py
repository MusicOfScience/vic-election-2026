"""Demographics for One Nation's district pattern: the Victoria 2026 test, and its use for NSW 2027.

Why One Nation: the NSW 2027 forecast places One Nation's ~24% from its 2023 Legislative Council
vote (~6%), damped by 0.92. Victoria 2026 is the closest natural experiment: One Nation went from a
few per cent in the 2022 federal House vote to 20.4% of the Assembly vote.

Test (set before any fit was looked at):
* target: each VIC district's 2026 One Nation share, as log(district share / mean district share);
* old map: the 2022 federal House One Nation share allocated to state districts (the repo's AEC
  surface), as a log ratio. This plays the part of the NSW 2023 Council map;
* demographics, fixed in advance (2021 Census, same boundaries): bachelor's degree or higher,
  born overseas, log population density, blue-collar occupations (technicians and trades,
  machinery operators and drivers, labourers), and median age;
* models: M0 = 0.92 x old map (the NSW 2027 rule, nothing fitted); M1 = fitted intercept and
  old-map slope; M2 = M1 plus the five demographics; M3 = demographics alone;
* score: leave-one-region-out over the eight VIC regions (each region's 11 districts are
  predicted by a fit on the other 77), RMSE in log ratio and in percentage points when the
  pattern is scaled to the actual statewide share;
* adoption rule: demographics enter the NSW forecast only if M2 beats M1 by at least 10% in
  held-out RMSE (points), and every demographic coefficient keeps its sign in all eight folds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEMOGRAPHICS = ("pct_bachelor_or_higher", "pct_born_overseas", "log_density", "pct_blue_collar", "median_age")
RIDGE = 1.0      # on standardised predictors; light shrinkage, fixed in advance
VIC_RESULTS = "model/data/validation/postelection-2026/vec_2026_assembly_results.csv"
VIC_AEC_SURFACE = "model/data/processed/aec_2022_state_district_party_surface_vic.csv.gz"
VIC_PROFILES = "data/vic/census/2021/district_profiles.csv"
NSW_PROFILES = "data/nsw/census/2021/district_profiles.csv"
MIN_SHARE = 0.003


def features(profiles: pd.DataFrame) -> pd.DataFrame:
    p = profiles.set_index("slug")
    return pd.DataFrame({
        "pct_bachelor_or_higher": p.pct_bachelor_or_higher,
        "pct_born_overseas": p.pct_born_overseas,
        "log_density": np.log(p.density_per_sqkm.clip(lower=0.1)),
        "pct_blue_collar": p.pct_occ_technicians_trades + p.pct_occ_machinery_drivers + p.pct_occ_labourers,
        "median_age": p.median_age,
    })


def _logratio(s: pd.Series) -> pd.Series:
    s = s.clip(lower=MIN_SHARE)
    return np.log(s / s.mean())


def vic_frame(repo_root) -> pd.DataFrame:
    from pathlib import Path
    root = Path(repo_root)
    r = pd.read_csv(root / VIC_RESULTS).set_index("district_id")
    a = pd.read_csv(root / VIC_AEC_SURFACE)
    old = a[a.party_id == "ON"].set_index("district_id").formal_party_share.reindex(r.index).fillna(0.0)
    df = features(pd.read_csv(root / VIC_PROFILES)).reindex(r.index)
    df["y"] = _logratio(r.votes_onp / r.formal_votes)
    df["share"] = r.votes_onp / r.formal_votes
    df["old"] = _logratio(old)
    df["region"] = r.region_name
    df["formal"] = r.formal_votes
    return df


def _fit(X: np.ndarray, y: np.ndarray, ridge: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1
    Z = (X - mu) / sd
    Z1 = np.column_stack([np.ones(len(Z)), Z])
    pen = np.eye(Z1.shape[1]) * ridge
    pen[0, 0] = 0
    beta = np.linalg.solve(Z1.T @ Z1 + pen, Z1.T @ y)
    return beta, mu, sd


def _predict(beta, mu, sd, X):
    return np.column_stack([np.ones(len(X)), (X - mu) / sd]) @ beta


def _points(pred_log: np.ndarray, df: pd.DataFrame) -> np.ndarray:
    """Turn a log-ratio pattern into district shares that sum to the actual statewide share."""
    w = df.formal.to_numpy(float)
    state = float((df.share * w).sum() / w.sum())
    raw = np.exp(pred_log)
    return raw * state / float((raw * w).sum() / w.sum())


MODELS = {"M1_old_map": ("old",), "M2_old_map_plus_demographics": ("old", *DEMOGRAPHICS), "M3_demographics_only": DEMOGRAPHICS}


def vic_test(repo_root) -> dict:
    df = vic_frame(repo_root)
    y = df.y.to_numpy(float)
    out = {"districts": int(len(df)), "statewide_share_pct": round(100 * float((df.share * df.formal).sum() / df.formal.sum()), 2),
           "models": {}}
    preds = {"M0_fixed_0.92_old_map": 0.92 * df.old.to_numpy(float)}
    signs = {}
    for name, cols in MODELS.items():
        X = df.loc[:, list(cols)].to_numpy(float)
        p = np.zeros(len(df))
        fold_betas = []
        for reg in sorted(df.region.unique()):
            test = (df.region == reg).to_numpy()
            beta, mu, sd = _fit(X[~test], y[~test], RIDGE)
            p[test] = _predict(beta, mu, sd, X[test])
            fold_betas.append(beta[1:])
        preds[name] = p
        full, mu, sd = _fit(X, y, RIDGE)
        signs[name] = {c: {"full_sample_std_coef": round(float(b), 4),
                           "same_sign_all_folds": bool(np.all(np.sign(np.array(fold_betas)[:, i]) == np.sign(b)))}
                       for i, (c, b) in enumerate(zip(cols, full[1:]))}
    actual_pts = 100 * df.share.to_numpy(float)
    for name, p in preds.items():
        pts = 100 * _points(p, df)
        out["models"][name] = {"rmse_log": round(float(np.sqrt(np.mean((p - y) ** 2))), 4),
                               "rmse_pts": round(float(np.sqrt(np.mean((pts - actual_pts) ** 2))), 2),
                               "mae_pts": round(float(np.mean(np.abs(pts - actual_pts))), 2),
                               "coefficients": signs.get(name)}
    m1, m2 = out["models"]["M1_old_map"]["rmse_pts"], out["models"]["M2_old_map_plus_demographics"]["rmse_pts"]
    stable = all(v["same_sign_all_folds"] for c, v in signs["M2_old_map_plus_demographics"].items() if c != "old")
    out["improvement_m2_over_m1_pct"] = round(100 * (m1 - m2) / m1, 1)
    out["adopt"] = bool((m1 - m2) / m1 >= 0.10 and stable)
    out["rule"] = "adopt if M2 beats M1 by >= 10% held-out RMSE (points) and every demographic coefficient keeps its sign in all 8 folds"
    return out


def nsw_onp_pattern(repo_root) -> pd.Series:
    """One Nation's 2027 district pattern for NSW: M2 fitted on all 88 VIC districts, applied to NSW with
    the NSW 2023 Council map in place of the VIC federal map. Returned as log(district / statewide), centred
    so the enrolment-weighted mean of exp(pattern) is 1, like the Council-map pattern it replaces."""
    from pathlib import Path
    from .cycles import onp_local_log
    root = Path(repo_root)
    vic = vic_frame(root)
    cols = ["old", *DEMOGRAPHICS]
    beta, mu, sd = _fit(vic.loc[:, cols].to_numpy(float), vic.y.to_numpy(float), RIDGE)
    prof = pd.read_csv(root / NSW_PROFILES)
    X = features(prof)
    lc = onp_local_log(root).reindex(X.index)
    X.insert(0, "old", lc - lc.mean())
    pred = pd.Series(_predict(beta, mu, sd, X.loc[:, cols].to_numpy(float)), index=X.index)
    w = prof.set_index("slug").enrolment_2023.reindex(X.index).astype(float)
    return pred - np.log(float((np.exp(pred) * w).sum() / w.sum()))
