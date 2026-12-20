"""Run the NSW 2027 forecast and write its outputs.

Usage:
  python3 model/scripts/nsw_forecast.py --cutoff 2026-12-19 [--sims 2000]
  python3 model/scripts/nsw_forecast.py --cutoff 2027-01-04 --skip-if-unchanged --summary summary.md   (weekly run)
  python3 model/scripts/nsw_forecast.py --cutoff 2027-03-12 --freeze --sims 10000                      (final run)

Writes data/nsw/forecast/2027/<cutoff>.json (the dated run, kept),
app/nsw/2027/forecast.generated.json (what the /nsw/2027/ page shows) and
app/nsw/2027/history.generated.json (one row per dated run, rebuilt from the dated files).
--freeze writes data/nsw/forecast/2027/final/ (forecast.json and a manifest of input hashes) instead.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.jurisdictions.nsw import runs  # noqa: E402
from elections_engine.jurisdictions.nsw.cycles import load_polls  # noqa: E402
from elections_engine.jurisdictions.nsw.forecast import run  # noqa: E402


def write_history() -> None:
    page = ROOT / "app/nsw/2027/history.generated.json"
    page.write_text(json.dumps(runs.history(ROOT), indent=1) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", required=True, help="last poll fieldwork date to admit (YYYY-MM-DD)")
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--skip-if-unchanged", action="store_true",
                    help="write nothing when the inputs match the latest dated run, or when the final run is frozen")
    ap.add_argument("--summary", help="write a markdown summary of what changed since the previous run")
    ap.add_argument("--freeze", action="store_true", help="write the frozen final run (once, cutoff on or before 12 March 2027)")
    a = ap.parse_args()
    cutoff = date.fromisoformat(a.cutoff)
    fingerprint = runs.inputs_sha256(ROOT)
    prev = runs.latest_run(ROOT)
    if a.skip_if_unchanged:
        if runs.frozen(ROOT):
            print("skipped: the final run is frozen")
            return
        if cutoff > runs.FREEZE_DEADLINE:
            print(f"skipped: cutoff {cutoff} is after the freeze deadline")
            return
        if prev is not None and prev.get("inputs_sha256") == fingerprint:
            print(f"skipped: inputs unchanged since the run of {prev['cutoff']}")
            return
    out = run(ROOT, cutoff, sims=a.sims)
    out["inputs_sha256"] = fingerprint
    if a.freeze:
        out["frozen"] = True
    text = json.dumps(out, indent=1, default=float) + "\n"
    if a.freeze:
        manifest = runs.write_freeze(ROOT, out, text)
        print(f"wrote {manifest.relative_to(ROOT)}")
    else:
        dated = ROOT / f"{runs.RUN_DIR}/{a.cutoff}.json"
        dated.parent.mkdir(parents=True, exist_ok=True)
        dated.write_text(text)
        print(f"wrote {dated.relative_to(ROOT)}")
    page = ROOT / "app/nsw/2027/forecast.generated.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text)
    write_history()
    if a.summary:
        before = prev if prev is not None and prev["cutoff"] != out["cutoff"] else None
        Path(a.summary).write_text(runs.change_summary(before, out, load_polls(ROOT, 2027, cutoff)))


if __name__ == "__main__":
    main()
