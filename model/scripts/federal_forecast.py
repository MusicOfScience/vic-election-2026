"""Run the federal House forecast (next election) or its backtests and write the outputs.

    python3 model/scripts/federal_forecast.py --cutoff 2026-12-20        # dated run
    python3 model/scripts/federal_forecast.py --backtest                 # 2022 and 2025 folds

Writes data/federal/forecast/<cutoff>.json, or data/federal/backtests/house_<year>.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model" / "src"))

from elections_engine.jurisdictions.federal import forecast as F  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", help="admit polls with fieldwork ending before this date (YYYY-MM-DD)")
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--backtest", action="store_true")
    args = ap.parse_args()
    if args.backtest:
        for y in (2022, 2025):
            out = F.backtest(ROOT, y, sims=args.sims)
            path = ROOT / f"data/federal/backtests/house_{y}.json"
            path.write_text(json.dumps(out, indent=1, default=str) + "\n")
            print(y, out["as_was"]["winner_accuracy"], "baseline", out["hold_baseline_winner_accuracy"])
        return
    cutoff = date.fromisoformat(args.cutoff)
    out = F.run(ROOT, cutoff, sims=args.sims)
    path = ROOT / f"data/federal/forecast/{cutoff.isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, default=float) + "\n")
    s = out["seats_by_family"]
    print(path.relative_to(ROOT), {f: s[f]["mean"] for f in s}, out["probabilities"])


if __name__ == "__main__":
    main()
