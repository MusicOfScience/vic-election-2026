"""Run the federal forecast (next election: House and Senate) or its backtests and write the outputs.

    python3 model/scripts/federal_forecast.py --cutoff 2026-12-20                    # dated run
    python3 model/scripts/federal_forecast.py --cutoff 2026-12-21 --skip-if-unchanged --summary s.md
    python3 model/scripts/federal_forecast.py --cutoff 2028-04-10 --freeze --sims 10000   # after the writs
    python3 model/scripts/federal_forecast.py --backtest                             # 2022 and 2025 folds

Writes data/federal/forecast/<cutoff>.json (the dated run, kept), app/federal/next/forecast.generated.json
(what the /federal/next/ page shows), app/federal/next/history.generated.json (one row per dated run)
and app/federal/next/backtests.generated.json (the 2022 and 2025 backtest scores).
--freeze writes data/federal/forecast/final/ (forecast.json and a manifest of input hashes) instead of a dated run.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model" / "src"))

from elections_engine.jurisdictions.federal import forecast as F, runs  # noqa: E402
from elections_engine.jurisdictions.federal.cycles import load_polls  # noqa: E402

PAGE = ROOT / "app/federal/next"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", help="admit polls with fieldwork ending before this date (YYYY-MM-DD)")
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--backtest", action="store_true")
    ap.add_argument("--skip-if-unchanged", action="store_true", help="write nothing when the inputs match the latest run")
    ap.add_argument("--summary", help="write a markdown summary of what changed since the previous run")
    ap.add_argument("--freeze", action="store_true", help="write the frozen final run (once, after the writs are issued)")
    args = ap.parse_args()
    if args.backtest:
        for y in (2022, 2025):
            out = F.backtest(ROOT, y, sims=args.sims)
            (ROOT / f"data/federal/backtests/house_{y}.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
            print(y, out["as_was"]["winner_accuracy"], "baseline", out["hold_baseline_winner_accuracy"])
        return
    cutoff = date.fromisoformat(args.cutoff)
    fingerprint = runs.inputs_sha256(ROOT)
    prev = runs.latest_run(ROOT)
    if args.skip_if_unchanged:
        if runs.frozen(ROOT):
            print("skipped: the final run is frozen")
            return
        if prev is not None and prev.get("inputs_sha256") == fingerprint:
            print(f"skipped: inputs unchanged since the run of {prev['cutoff']}")
            return
    out = F.run(ROOT, cutoff, sims=args.sims)
    out["inputs_sha256"] = fingerprint
    if args.freeze:
        out["frozen"] = True
    text = json.dumps(out, indent=1, default=float) + "\n"
    if args.freeze:
        print("wrote", runs.write_freeze(ROOT, out, text).relative_to(ROOT))
    else:
        path = ROOT / f"{runs.RUN_DIR}/{cutoff.isoformat()}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print("wrote", path.relative_to(ROOT))
    PAGE.mkdir(parents=True, exist_ok=True)
    (PAGE / "forecast.generated.json").write_text(text)
    (PAGE / "history.generated.json").write_text(json.dumps(runs.history(ROOT), indent=1) + "\n")
    (PAGE / "backtests.generated.json").write_text(json.dumps(runs.backtest_summary(ROOT), indent=1) + "\n")
    if args.summary:
        before = prev if prev is not None and prev["cutoff"] != out["cutoff"] else None
        Path(args.summary).write_text(runs.change_summary(before, out, load_polls(ROOT, 2028, cutoff)))
    s = out["seats_by_family"]
    print({f: s[f]["mean"] for f in s}, out["probabilities"]["no_majority"])


if __name__ == "__main__":
    main()
