"""Write the VIC 2026 S3 (eve) district win probabilities used by the MRP comparison.

Needs the staged eve inputs: VIC_EVE_STAGE=/path bash model/scripts/postelection_2026/stage_eve_inputs.sh
Then: python model/scripts/postelection_2026/s3_district_win.py /path
"""
import sys, json
from pathlib import Path
sys.path.insert(0, "model/src")
import numpy as np, pandas as pd
from elections_engine.flows import affinity_matrix, fit_spatial_flows
from elections_engine.jurisdictions.vic.cycles import load_cycle
from elections_engine.rules import load_rules
from elections_engine.simulate import simulate
from elections_engine.score import score
M = Path("model"); stage = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/vic-eve-stage") / "model"
rules = load_rules("vic")
cyc = load_cycle(M, 2026, stage_model_dir=stage, include_held_polls=True)
cfg = json.load(open("model/data/engine_v2/staged_run/2026.json"))["stages"]["S3"]["config"]
L = affinity_matrix(fit_spatial_flows(rules.flow_dir(M), rules.federal_before(2026), state=rules.flows["state"]))
res = simulate(cyc, cfg, sims=2000, seed=20260826, flow_affinity=L)
s = score(cyc, res); print({k: s[k] for k in ("winner_accuracy", "brier", "log_loss")})
out = pd.DataFrame(res.win, columns=list(res.families)); out.insert(0, "district_id", res.district_ids)
out.to_csv("model/data/engine_v2/staged_run/2026_S3_district_win.csv", index=False)
