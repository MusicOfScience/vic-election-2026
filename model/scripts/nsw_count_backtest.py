"""NSW count-rule backtest on observed first preferences (2015, 2019, 2023).

Usage: python3 model/scripts/nsw_count_backtest.py [--out data/nsw/backtests/count_check.json]
Writes the three folds and the flow and exhaustion fits that 2027 will use.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model/src"))

from elections_engine.jurisdictions.nsw import count_check as C  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "data/nsw/backtests/count_check.json"))
    args = ap.parse_args()
    folds = [C.run(REPO, y) for y in (2015, 2019, 2023)]
    fit2027 = C.fitted_inputs(REPO, 2027)
    out = {"description": "Count rules fed actual district first preferences; flows and exhaustion fitted on earlier NSWEC counts only (2015 is leave-one-out, not blind).",
           "folds": folds,
           "for_2027": {"train_years": fit2027["train_years"],
                        "exhaustion_rates": {k: round(v, 4) for k, v in fit2027["exhaustion"].items()},
                        "state_flow_fit": {k: fit2027["state"][k] for k in ("positions", "appeal", "tau", "observations")},
                        "federal_flow_fit_2025": {k: fit2027["federal"][k] for k in ("positions", "appeal", "tau", "observations")}}}
    path = Path(args.out); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    for f in folds:
        print(f["year"], "blind" if f["blind"] else "not blind", {k: (v["winner_accuracy"], v["tcp_mae"], v["exhausted_mae_pct_formal"]) for k, v in f["variants"].items()})


if __name__ == "__main__":
    main()
