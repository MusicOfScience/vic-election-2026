"""Staged blind run of the v2 engine.

Stages are cumulative:
  S0  production replica (five-family count, hand prior, production shocks, v1 polls)
  S1  + candidate-level, origin-tracked count with flows fitted to the previous federal election
  S2  + spatial noise and incumbency calibrated on the other historical cycles
  S3  + calibrated poll error (width set by the owner), recency/trend and full poll admission
  S4  + Council count over registered groups under the 2026 rules (2026 only)
Each cycle is run with the polls as they stood ("as-was") and with the statewide
vote set to the actual result ("oracle"), which isolates vote-to-seat conversion.

Usage:
  VIC_EVE_STAGE=/tmp/vic-eve-stage python3 model/scripts/staged_run.py --years 2010 2014 2018 2022 --stages S0 S1 S2
  ... --years 2026 --stages S0 S1 S2 S3 S4 --poll-sd ALP=2.3,LIB_NAT=2.7,ONP=3.0,GRN=2.0,OTH_IND=1.5   # the single 2026 scoring run
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import sys

import numpy as np

MODEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODEL / "src"))

from elections_engine.calibrate import fit_spatial, residuals  # noqa: E402
from elections_engine.flows import affinity_matrix, fit_spatial_flows  # noqa: E402
from elections_engine.jurisdictions.vic.council import simulate_council  # noqa: E402
from elections_engine.jurisdictions.vic.cycles import load_cycle  # noqa: E402
from elections_engine.rules import load_rules  # noqa: E402
from elections_engine.score import score  # noqa: E402
from elections_engine.simulate import require_supported, shift_to, simulate  # noqa: E402
import pandas as pd  # noqa: E402

HISTORICAL = (2010, 2014, 2018, 2022)
S0 = {"poll": {"mode": "v1", "half_life": 45, "floor": 0.035},
      "spatial": {"region_sd": 0.052, "district_sd": 0.145},
      "count": {"mode": "family", "concentration": 72}}


def stage_config(stage: str, year: int, spatial_fit: dict, poll_sd: dict | None) -> dict:
    cfg = copy.deepcopy(S0)
    if stage in {"S1", "S2", "S3", "S4"}:
        cfg["count"] = {"mode": "candidate", "state_noise": 0.25, "district_noise": 0.25}
    if stage in {"S2", "S3", "S4"}:
        rsd, dsd = dict(spatial_fit["region_sd"]), dict(spatial_fit["district_sd"])
        # One Nation has no state history: pre-registered rule, use the widest major-party value.
        rsd["ONP"] = max(rsd[f] for f in ("ALP", "LIB_NAT", "GRN"))
        dsd["ONP"] = max(dsd[f] for f in ("ALP", "LIB_NAT", "GRN"))
        cfg["spatial"] = {"region_sd": rsd, "district_sd": dsd, "incumbency": spatial_fit["incumbency"]}
    if stage in {"S3", "S4"}:
        if not poll_sd:
            raise SystemExit("S3 needs --poll-sd (the owner's shared-bias width decision)")
        cfg["poll"] = {"mode": "v2", "half_life": 21, "trend": True, "trend_damping": 0.5,
                       "error_sd": poll_sd, "rho_alp_coalition": -0.5}
    return cfg


COUNCIL_FAM = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")


def council_score(state_draws, stage, oracle, stage_dir, L) -> dict:
    """Council seats under the stage's count (production pooled count before S4)."""
    out = pd.read_csv(MODEL / "data/validation/postelection-2026/vec_2026_council_outcome.csv").set_index("family")
    draws = state_draws[:500]
    if oracle:
        draws = shift_to(draws, out.loc[list(COUNCIL_FAM), "first_preference_pct"].to_numpy() / 100)
    seats = simulate_council(MODEL, stage_dir, draws, mode="v2" if stage == "S4" else "production", L=L)
    lo, hi = np.quantile(seats, [.1, .9], axis=0)
    actual = out.loc[list(COUNCIL_FAM), "seats"].to_numpy()
    return {"seats_mean": {f: round(float(seats[:, j].mean()), 1) for j, f in enumerate(COUNCIL_FAM)},
            "seats_actual": {f: int(actual[j]) for j, f in enumerate(COUNCIL_FAM)},
            "seat_mae": round(float(np.abs(seats.mean(0) - actual).mean()), 2),
            "seats_in_80": {f: bool(lo[j] <= actual[j] <= hi[j]) for j, f in enumerate(COUNCIL_FAM)}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="+", type=int, required=True)
    ap.add_argument("--stages", nargs="+", default=["S0", "S1", "S2"])
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--poll-sd", default="")
    ap.add_argument("--out", default=str(MODEL / "data/engine_v2/staged_run"))
    args = ap.parse_args()
    stage_dir = Path(os.environ.get("VIC_EVE_STAGE", "/tmp/vic-eve-stage")) / "model"
    poll_sd = {k: float(v) for k, v in (x.split("=") for x in args.poll_sd.split(",") if x)} or None
    out_dir = Path(args.out); out_dir.mkdir(parents=True, exist_ok=True)
    rules = load_rules("vic")
    require_supported(rules)
    hist = {y: load_cycle(MODEL, y, stage_model_dir=stage_dir) for y in HISTORICAL}
    hist_resid = {y: residuals(c, S0) for y, c in hist.items()}
    for year in args.years:
        cyc = hist.get(year) or load_cycle(MODEL, year, stage_model_dir=stage_dir)
        # Leave-one-out for historical cycles; all four for 2026.
        train = [hist_resid[y] for y in HISTORICAL if y != year]
        spatial_fit = fit_spatial(train, cyc.families)
        L = affinity_matrix(fit_spatial_flows(rules.flow_dir(MODEL), rules.federal_before(year), state=rules.flows["state"]))
        actual = np.array([cyc.outcome["statewide"][f] for f in cyc.families]) / 100
        results = {"year": year, "spatial_fit": spatial_fit, "stages": {}}
        for stage in args.stages:
            run_cyc = cyc
            if year == 2026 and stage in {"S3", "S4"}:
                run_cyc = load_cycle(MODEL, year, stage_model_dir=stage_dir, include_held_polls=True)
            cfg = stage_config(stage, year, spatial_fit, poll_sd)
            res = {}
            for setting, oracle in (("as_was", None), ("oracle_statewide", actual)):
                r = simulate(run_cyc, cfg, sims=args.sims, oracle_state=oracle, flow_affinity=L)
                res[setting] = score(run_cyc, r)
                if year == 2026:
                    res[setting]["council"] = council_score(r.state_draws, stage, oracle is not None, stage_dir, L)
            results["stages"][stage] = {"config": cfg, **res}
            print(year, stage, json.dumps({k: {m: res[k][m] for m in ("winner_accuracy", "brier", "log_loss", "district_primary_mae", "final_pair_accuracy", "tcp_mae", "seats_mean")} for k in res}))
        (out_dir / f"{year}.json").write_text(json.dumps(results, indent=1, default=float))


if __name__ == "__main__":
    main()
