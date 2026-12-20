"""Run the NSW full-forecast backtest folds and write data/nsw/backtests/forecast_<year>.json.

Usage:
  python3 model/scripts/nsw_backtest.py --years 2019 [--sims 2000]

What each fold may use is set in model/src/elections_engine/jurisdictions/nsw/backtest.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.jurisdictions.nsw.backtest import run_fold  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=[2019])
    ap.add_argument("--sims", type=int, default=2000)
    a = ap.parse_args()
    for year in a.years:
        out = run_fold(ROOT, year, sims=a.sims)
        path = ROOT / f"data/nsw/backtests/forecast_{year}.json"
        path.write_text(json.dumps(out, indent=1, default=float) + "\n")
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
