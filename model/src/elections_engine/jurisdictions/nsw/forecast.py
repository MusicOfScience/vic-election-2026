"""NSW 2027 Legislative Assembly forecast.

Configuration is fixed here before any 2027 output is looked at:
* polls: v2 (recency average with house effects, damped trend, calibrated total error) with the
  error widths the owner chose for VIC 2026 ("historical width").
* spatial: for each family the larger of the NSW 2019 calibration (2015 -> 2019, one cycle, four
  regions) and the VIC four-cycle calibration, because one NSW cycle is too thin to narrow the
  spread on its own. Incumbency uses the VIC four-cycle estimate for the same reason. One Nation
  takes the widest major-party value (the VIC rule: no state history).
* count: candidate-level, origin-tracked, with flows and per-group exhaustion fitted to the NSW
  2015-2023 distributions of preferences (the PR 4 count check's V2 variant).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np

from ...calibrate import fit_spatial, residuals
from ...flows import affinity_matrix
from ...rules import load_rules
from ...simulate import require_supported, simulate
from ...state_flows import exhaustion_vector
from . import council as C
from . import results as R
from .count_check import fitted_inputs
from .cycles import FAMILIES, load_calibration_cycle_2019, load_cycle_2027

POLL_ERROR_SD = {"ALP": 2.3, "LIB_NAT": 2.7, "ONP": 3.0, "GRN": 2.0, "OTH_IND": 1.5}
VIC_SPATIAL = "model/data/engine_v2/staged_run/2026.json"
MAJORITY = 47
SEATS = 93


def spatial_config(repo_root) -> dict:
    root = Path(repo_root)
    vic = json.loads((root / VIC_SPATIAL).read_text())["spatial_fit"]
    c19 = load_calibration_cycle_2019(repo_root)
    nsw = fit_spatial([residuals(c19, {})], c19.families)
    rsd = {f: max(nsw["region_sd"][f], vic["region_sd"][f]) for f in ("ALP", "LIB_NAT", "GRN", "OTH_IND")}
    dsd = {f: max(nsw["district_sd"][f], vic["district_sd"][f]) for f in ("ALP", "LIB_NAT", "GRN", "OTH_IND")}
    rsd["ONP"] = max(rsd[f] for f in ("ALP", "LIB_NAT", "GRN"))
    dsd["ONP"] = max(dsd[f] for f in ("ALP", "LIB_NAT", "GRN"))
    return {"region_sd": rsd, "district_sd": dsd, "incumbency": vic["incumbency"],
            "_sources": {"nsw_2019": nsw, "vic_2010_2022": vic}}


PERSONAL_VOTE_CASES = "data/shared/personal_vote/sitting_independents.csv"


def personal_vote_retention(repo_root, exclude: tuple = ()) -> float:
    """Least-squares slope through the origin of a sitting independent's log share change on the
    statewide Other/Independent log change, over every defence in ``sitting_independents.csv``.
    1 would mean the full statewide swing; 0 a vote that ignores it."""
    import pandas as pd
    c = pd.read_csv(Path(repo_root) / PERSONAL_VOTE_CASES)
    c = c[~c.cycle.isin(exclude)]
    x = c.statewide_oth_ind_log_change.to_numpy(float)
    y = np.log(c.outcome_oth_ind_share.to_numpy(float) / c.prior_oth_ind_share.to_numpy(float))
    return float((x * y).sum() / (x * x).sum())


def config(repo_root) -> dict:
    sp = spatial_config(repo_root)
    sp["personal_vote"] = {"OTH_IND": round(personal_vote_retention(repo_root), 4)}
    return {"poll": {"mode": "v2", "half_life": 21, "trend": True, "trend_damping": 0.5,
                     "error_sd": POLL_ERROR_SD, "rho_alp_coalition": -0.5},
            "spatial": {k: v for k, v in sp.items() if not k.startswith("_")},
            "count": {"mode": "candidate", "state_noise": 0.25, "district_noise": 0.25},
            "_spatial_sources": sp["_sources"]}


def _count_check(repo_root) -> list:
    """The PR 4 count-rule backtest (V2, the variant used here), as committed."""
    path = Path(repo_root) / "data/nsw/backtests/count_check.json"
    if not path.exists():
        return []
    raw = json.loads(path.read_text())
    folds = raw if isinstance(raw, list) else raw.get("folds", raw.get("years", []))
    out = []
    for f in folds:
        v = f["variants"]["V2_state_flows_with_exhaustion"]
        v0 = f["variants"]["V0_federal_flows_compulsory"]
        out.append({"year": f["year"], "blind": f["blind"], "winner_accuracy": v["winner_accuracy"], "tcp_mae": v["tcp_mae"],
                    "exhausted_mae": v["exhausted_mae_pct_formal"], "compulsory_tcp_mae": v0["tcp_mae"],
                    "compulsory_exhausted_mae": v0["exhausted_mae_pct_formal"]})
    return out


def _pct(x, q):
    return float(np.quantile(x, q))


def run(repo_root, cutoff: date, sims: int = 2000, seed: int = 20270313) -> dict:
    rules = load_rules("nsw")
    require_supported(rules)
    cyc = load_cycle_2027(repo_root, cutoff)
    cfg = config(repo_root)
    fit = fitted_inputs(repo_root, 2027)
    L = affinity_matrix(fit["state"])
    e = exhaustion_vector(fit["exhaustion"])
    res = simulate(cyc, cfg, sims=sims, seed=seed, flow_affinity=L, exhaustion=e)
    fam = list(res.families)
    ch = res.chamber
    alp, coal = ch[:, fam.index("ALP")], ch[:, fam.index("LIB_NAT")]
    d = cyc.districts.reset_index(drop=True)
    districts = []
    for k, did in enumerate(res.district_ids):
        pc = res.pair_counts[k]
        top = sorted(pc.items(), key=lambda kv: -kv[1][0])[:3]
        pairs = []
        for key, (n, s) in top:
            fs = sorted(key)
            names = [fam[i] for i in fs] if len(fs) == 2 else [fam[fs[0]], fam[fs[0]]]
            pairs.append({"pair": names, "probability": round(n / sims, 3),
                          "first_share_pct": round(100 * s / n, 1) if n else None})
        row = d.iloc[k]
        districts.append({
            "id": did, "name": row.district_name, "region": row.region_name, "incumbent": row.incumbent,
            "win": {f: round(float(res.win[k, j]), 3) for j, f in enumerate(fam)},
            "primary_pct": {f: round(100 * float(res.primary[k, j]), 1) for j, f in enumerate(fam)},
            "prior_2023_pct": {f: round(100 * float(row[f]), 1) for f in fam},
            "exhausted_pct": round(100 * float(res.exhausted[k]), 1),
            "final_pairs": pairs})
    seats = {f: {"mean": round(float(ch[:, j].mean()), 1), "p10": _pct(ch[:, j], .1), "median": _pct(ch[:, j], .5),
                 "p90": _pct(ch[:, j], .9)} for j, f in enumerate(fam)}
    hist = {f: np.bincount(ch[:, j], minlength=SEATS + 1).tolist() for j, f in enumerate(fam)}
    state = res.state_draws
    lc = C.forecast(repo_root, state, fam, L, np.random.default_rng(seed + 1))
    lc_fam = {f: {"mean": round(float(v.mean()), 1), "p10": _pct(v, .1), "median": _pct(v, .5), "p90": _pct(v, .9),
                  "continuing": C.CONTINUING_2023[f],
                  "chamber_mean": round(float(v.mean()) + C.CONTINUING_2023[f], 1)} for f, v in lc["family_seats"].items()}
    lc_groups = []
    for k, name in enumerate(lc["names"]):
        sk = lc["seats"][:, k]
        if sk.mean() < 0.02 and lc["shares"][:, k].mean() < 0.01:
            continue
        lc_groups.append({"name": name, "family": lc["families"][k], "vote_pct": round(100 * float(lc["shares"][:, k].mean()), 1),
                          "seats_mean": round(float(sk.mean()), 2), "p_at_least_one": round(float((sk >= 1).mean()), 3)})
    lc_groups.sort(key=lambda g: -g["seats_mean"])
    council = {"seats_up": C.SEATS, "quota": "formal / 22", "chamber": 42, "families": lc_fam, "groups": lc_groups,
               "exhaustion": round(lc["exhaustion"], 3), "lc_la_ratios": {k: round(v, 3) for k, v in lc["ratios"].items()},
               "backtest": C.backtest(repo_root, lambda y: affinity_matrix(fitted_inputs(repo_root, y)["state"]))}
    expert = _expert_blend(repo_root, districts, fam)
    out = {
        "election": "nsw-2027", "house": "Legislative Assembly", "seats": SEATS, "majority": MAJORITY,
        "cutoff": cutoff.isoformat(), "sims": sims, "seed": seed,
        "polls_used": len(cyc.polls), "latest_poll": cyc.polls.date.max().date().isoformat(),
        "statewide_pct": {f: {"centre": round(100 * float(res.state_centre[j]), 1),
                              "p10": round(100 * _pct(state[:, j], .1), 1), "p90": round(100 * _pct(state[:, j], .9), 1)}
                          for j, f in enumerate(fam)},
        "seats_by_family": seats, "seat_histogram": hist,
        "seats_held": {f: int((d.incumbent == f).sum()) for f in fam},
        "result_2023_pct": {f: round(float(v), 1) for f, v in R.outcome(repo_root, 2023)["statewide"].items()},
        "probabilities": {
            "alp_majority": round(float((alp >= MAJORITY).mean()), 3),
            "coalition_majority": round(float((coal >= MAJORITY).mean()), 3),
            "no_majority": round(float(((alp < MAJORITY) & (coal < MAJORITY)).mean()), 3),
            "alp_most_seats": round(float((alp > np.max(np.delete(ch, fam.index("ALP"), 1), axis=1)).mean()), 3),
            "coalition_most_seats": round(float((coal > np.max(np.delete(ch, fam.index("LIB_NAT"), 1), axis=1)).mean()), 3),
        },
        "exhausted_pct_mean": round(float(np.mean([x["exhausted_pct"] for x in districts])), 1),
        "districts": districts,
        "council": council,
        "count_check": _count_check(repo_root),
        "config": {k: v for k, v in cfg.items() if not k.startswith("_")},
        "spatial_sources": cfg["_spatial_sources"],
        "count_inputs": {"train_years": fit["train_years"],
                         "exhaustion_rates": {k: round(v, 3) for k, v in fit["exhaustion"].items()}},
        "assumptions": [
            "Nominations are not yet published: the ballot is the 2023 field plus One Nation in every district.",
            "Every 2023 independent or minor-party candidate with at least 3% recontests, except in Kiama, where the 2025 by-election field is used.",
            "In seats held by an independent, the Ind/Other vote follows 45% of the statewide change (fitted on 7 sitting-independent defences, VIC 2010-2022 and NSW 2019).",
            "One Nation's district pattern combines its 2023 Legislative Council vote with five Census measures, weighted as they predicted One Nation's VIC 2026 vote.",
            "One Nation preference flows and exhaustion come from its few 2015-2023 NSW counts and are the least certain input.",
        ],
    }
    if expert is not None:
        out["expert"] = expert
    return out


def _expert_blend(repo_root, districts: list, fam: list) -> dict | None:
    """When a NSW seat-level MRP has been added (data/nsw/expert/mrp.csv), blend it into each district's
    win probabilities with the weight set on VIC 2026 (elections_engine.expert). The simulated seat
    distribution is left as the model's own; the blend adds expected seats beside it."""
    from ...expert import MRP_WEIGHT, PARTY_FAMILY, blend, mrp_matrix, nsw_mrp
    m = nsw_mrp(repo_root)
    if m is None:
        return None
    m = m.set_index("district_id")
    rows = [x for x in districts if x["id"] in m.index]
    P = np.array([[x["win"][f] for f in fam] for x in rows])
    M = mrp_matrix([PARTY_FAMILY[m.loc[x["id"], "projected_party"]] for x in rows],
                   np.array([m.loc[x["id"], "chance_pct"] / 100 for x in rows]), P, fam)
    B = blend(P, M, MRP_WEIGHT)
    for x, b in zip(rows, B):
        x["win_blended"] = {f: round(float(v), 3) for f, v in zip(fam, b)}
        x["mrp"] = {"projected": PARTY_FAMILY[m.loc[x["id"], "projected_party"]], "chance": float(m.loc[x["id"], "chance_pct"]) / 100}
    return {"source": str(m.source.iloc[0]), "published": str(m.published.iloc[0]), "weight": MRP_WEIGHT,
            "districts": len(rows), "expected_seats_blended": {f: round(float(B[:, j].sum()), 1) for j, f in enumerate(fam)}}
