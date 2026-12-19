"""Staged blind run of the v2 engine.

Stages are cumulative:
  S0  production replica (five-family count, hand prior, production shocks, v1 polls)
  S1  + candidate-level, origin-tracked count with flows fitted to the previous federal election
  S2  + spatial noise and incumbency calibrated on the other historical cycles
  S3  + calibrated poll error (width set by the owner), recency/trend and full poll admission
Each cycle is run with the polls as they stood ("as-was") and with the statewide
vote set to the actual result ("oracle"), which isolates vote-to-seat conversion.

Usage:
  VIC_EVE_STAGE=/tmp/vic-eve-stage python3 model/scripts/staged_run.py --years 2010 2014 2018 2022 --stages S0 S1 S2
  ... --years 2026 --stages S0 S1 S2 S3 --poll-sd ALP=2.5,LIB_NAT=2.5,...   # the single 2026 scoring run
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

from vicforecast.engine.calibrate import fit_spatial, residuals  # noqa: E402
from vicforecast.engine.cycles import load_cycle  # noqa: E402
from vicforecast.engine.flows import FEDERAL_BEFORE, affinity_matrix, fit_spatial_flows  # noqa: E402
from vicforecast.engine.score import score  # noqa: E402
from vicforecast.engine.simulate import simulate  # noqa: E402

HISTORICAL = (2010, 2014, 2018, 2022)
S0 = {"poll": {"mode": "v1", "half_life": 45, "floor": 0.035},
      "spatial": {"region_sd": 0.052, "district_sd": 0.145},
      "count": {"mode": "family", "concentration": 72}}


def stage_config(stage: str, year: int, spatial_fit: dict, poll_sd: dict | None) -> dict:
    cfg = copy.deepcopy(S0)
    if stage in {"S1", "S2", "S3"}:
        cfg["count"] = {"mode": "candidate", "state_noise": 0.25, "district_noise": 0.25}
    if stage in {"S2", "S3"}:
        rsd, dsd = dict(spatial_fit["region_sd"]), dict(spatial_fit["district_sd"])
        # One Nation has no state history: pre-registered rule, use the widest major-party value.
        rsd["ONP"] = max(rsd[f] for f in ("ALP", "LIB_NAT", "GRN"))
        dsd["ONP"] = max(dsd[f] for f in ("ALP", "LIB_NAT", "GRN"))
        cfg["spatial"] = {"region_sd": rsd, "district_sd": dsd, "incumbency": spatial_fit["incumbency"]}
    if stage == "S3":
        if not poll_sd:
            raise SystemExit("S3 needs --poll-sd (the owner's shared-bias width decision)")
        cfg["poll"] = {"mode": "v2", "half_life": 21, "trend": True, "trend_damping": 0.5,
                       "error_sd": poll_sd, "rho_alp_coalition": -0.5}
    return cfg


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
    hist = {y: load_cycle(MODEL, y, stage_model_dir=stage_dir) for y in HISTORICAL}
    hist_resid = {y: residuals(c, S0) for y, c in hist.items()}
    for year in args.years:
        include_held = year == 2026 and "S3" in args.stages
        cyc = hist.get(year) or load_cycle(MODEL, year, stage_model_dir=stage_dir)
        # Leave-one-out for historical cycles; all four for 2026.
        train = [hist_resid[y] for y in HISTORICAL if y != year]
        spatial_fit = fit_spatial(train, cyc.families)
        L = affinity_matrix(fit_spatial_flows(MODEL / "data/engine_v2/aec_flows", FEDERAL_BEFORE[year]))
        actual = np.array([cyc.outcome["statewide"][f] for f in cyc.families]) / 100
        results = {"year": year, "spatial_fit": spatial_fit, "stages": {}}
        for stage in args.stages:
            run_cyc = cyc
            if stage == "S3" and include_held:
                run_cyc = load_cycle(MODEL, year, stage_model_dir=stage_dir, include_held_polls=True)
            cfg = stage_config(stage, year, spatial_fit, poll_sd)
            res = {}
            for setting, oracle in (("as_was", None), ("oracle_statewide", actual)):
                r = simulate(run_cyc, cfg, sims=args.sims, oracle_state=oracle, flow_affinity=L)
                res[setting] = score(run_cyc, r)
            results["stages"][stage] = {"config": cfg, **res}
            print(year, stage, json.dumps({k: {m: res[k][m] for m in ("winner_accuracy", "brier", "log_loss", "district_primary_mae", "final_pair_accuracy", "tcp_mae", "seats_mean")} for k in res}))
        (out_dir / f"{year}.json").write_text(json.dumps(results, indent=1, default=float))


if __name__ == "__main__":
    main()
