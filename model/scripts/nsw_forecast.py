"""Run the NSW 2027 forecast and write its outputs.

Usage:
  python3 model/scripts/nsw_forecast.py --cutoff 2026-12-19 [--sims 2000]

Writes data/nsw/forecast/2027/<cutoff>.json (the dated run, kept) and
app/nsw/2027/forecast.generated.json (what the /nsw/2027/ page shows).
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.jurisdictions.nsw.forecast import run  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", required=True, help="last poll fieldwork date to admit (YYYY-MM-DD)")
    ap.add_argument("--sims", type=int, default=2000)
    a = ap.parse_args()
    out = run(ROOT, date.fromisoformat(a.cutoff), sims=a.sims)
    text = json.dumps(out, indent=1, default=float) + "\n"
    dated = ROOT / f"data/nsw/forecast/2027/{a.cutoff}.json"
    dated.parent.mkdir(parents=True, exist_ok=True)
    dated.write_text(text)
    page = ROOT / "app/nsw/2027/forecast.generated.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text)
    print(f"wrote {dated.relative_to(ROOT)} and {page.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
