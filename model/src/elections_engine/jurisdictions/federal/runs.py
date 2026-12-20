"""Bookkeeping for the dated federal runs: input fingerprints, the run history and the frozen final run.

As for NSW (``jurisdictions.nsw.runs``), with two differences:
* the inputs are the federal data and polls, the shared engine code and the federal rules file;
* the election has not been called, so there is no fixed freeze date. The final run is frozen on
  request (``--freeze``, after the writs are issued) and only once.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

RUN_DIR = "data/federal/forecast"
FINAL_DIR = RUN_DIR + "/final"
INPUT_ROOTS = ("data/federal", "model/src/elections_engine", "model/jurisdictions/federal.yml")
EXCLUDE = (RUN_DIR + "/", "data/federal/backtests/", "model/src/elections_engine/jurisdictions/federal/runs.py",
           "model/src/elections_engine/jurisdictions/nsw/", "model/src/elections_engine/jurisdictions/vic/")
FAM_LABEL = {"ALP": "Labor", "LIB_NAT": "Coalition", "ONP": "One Nation", "GRN": "Greens", "OTH_IND": "Ind/Other"}


def input_files(repo_root) -> list[str]:
    root = Path(repo_root)
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "--", *INPUT_ROOTS],
                             check=True, capture_output=True, text=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        out = [str(p.relative_to(root)) for r in INPUT_ROOTS for p in sorted((root / r).rglob("*") if (root / r).is_dir() else [root / r])
               if p.is_file() and "__pycache__" not in p.parts]
    return sorted(f for f in set(out) if not f.startswith(EXCLUDE) and (root / f).is_file())


def file_sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inputs_sha256(repo_root) -> str:
    root = Path(repo_root)
    h = hashlib.sha256()
    for f in input_files(root):
        h.update(f.encode() + b"\0" + file_sha256(root / f).encode() + b"\n")
    return h.hexdigest()


def dated_runs(repo_root) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((Path(repo_root) / RUN_DIR).glob("????-??-??.json"))]


def latest_run(repo_root) -> dict | None:
    runs = dated_runs(repo_root)
    return runs[-1] if runs else None


def _row(r: dict) -> dict:
    fam = list(r["national_pct"])
    sen = r.get("senate", {}).get("chamber_seats", {})
    return {"cutoff": r["cutoff"], "polls_used": r["polls_used"], "latest_poll": r["latest_poll"],
            "inputs_sha256": r.get("inputs_sha256"),
            "vote": {f: r["national_pct"][f]["centre"] for f in fam},
            "seats": {f: r["seats_by_family"][f]["mean"] for f in fam},
            "senate_chamber": {f: sen[f]["mean"] for f in sen},
            "no_majority": r["probabilities"]["no_majority"], "most_seats": r["probabilities"]["most_seats"]}


def history(repo_root) -> list[dict]:
    return [_row(r) for r in dated_runs(repo_root)]


def backtest_summary(repo_root) -> list[dict]:
    """One row per House backtest (2022, 2025) for the page: as-was accuracy against the hold-every-seat baseline."""
    out = []
    for p in sorted((Path(repo_root) / "data/federal/backtests").glob("house_*.json")):
        b = json.loads(p.read_text())
        a, s = b["as_was"], b.get("senate", {})
        out.append({"year": b["year"], "polls_used": b["polls_used"], "winner_accuracy": a["winner_accuracy"],
                    "hold_baseline": b["hold_baseline_winner_accuracy"], "brier": a["brier"],
                    "oracle_winner_accuracy": b["national_vote_set_to_actual"]["winner_accuracy"],
                    "seats_mean": a["seats_mean"], "seats_actual": a["seats_actual"],
                    "senate_seats_right": s.get("most_likely_split_seats_right"), "senate_seats": s.get("seats")})
    return out


def frozen(repo_root) -> bool:
    return (Path(repo_root) / FINAL_DIR / "manifest.json").exists()


def write_freeze(repo_root, out: dict, text: str) -> Path:
    root = Path(repo_root)
    if frozen(root):
        raise SystemExit("refusing to freeze: a frozen final run already exists")
    d = root / FINAL_DIR
    d.mkdir(parents=True, exist_ok=True)
    (d / "forecast.json").write_text(text)
    manifest = {"election": "federal-next", "cutoff": out["cutoff"], "sims": out["sims"], "seed": out["seed"],
                "frozen_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "inputs_sha256": out["inputs_sha256"],
                "output": {"path": FINAL_DIR + "/forecast.json", "sha256": file_sha256(d / "forecast.json")},
                "inputs": {f: file_sha256(root / f) for f in input_files(root)}}
    (d / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return d / "manifest.json"


def verify_freeze(repo_root) -> list[str]:
    root = Path(repo_root)
    m = json.loads((root / FINAL_DIR / "manifest.json").read_text())
    bad = [p for p, h in m["inputs"].items() if not (root / p).is_file() or file_sha256(root / p) != h]
    if file_sha256(root / m["output"]["path"]) != m["output"]["sha256"]:
        bad.append(m["output"]["path"])
    return bad


def _prob(x: float) -> str:
    return "<1%" if 0 < x < 0.005 else (">99%" if 0.995 <= x < 1 else f"{round(100 * x)}%")


def change_summary(prev: dict | None, cur: dict, polls) -> str:
    """Markdown for the weekly pull request: new polls since the previous run and what moved."""
    fam = list(cur["national_pct"])
    pp = lambda x: f"{x:+.1f}"
    lines = [f"Federal run of {cur['cutoff']}: {cur['polls_used']} polls to {cur['latest_poll']}, {cur['sims']:,} simulations.", ""]
    if prev is not None:
        new = polls[polls.date > prev["latest_poll"]]
        lines.append(f"**Polls admitted:** {prev['polls_used']} at the run of {prev['cutoff']}, {cur['polls_used']} now.")
        for r in new.itertuples():
            lines.append(f"- {r.date.date()} {r.pollster}: " + ", ".join(f"{FAM_LABEL[f]} {getattr(r, f):.0f}" for f in fam))
        lines.append("")
    lines.append("| | " + " | ".join(FAM_LABEL[f] for f in fam) + " |")
    lines.append("|---|" + "---|" * len(fam))
    lines.append("| Vote % | " + " | ".join(f"{cur['national_pct'][f]['centre']:.1f}" + (f" ({pp(cur['national_pct'][f]['centre'] - prev['national_pct'][f]['centre'])})" if prev else "") for f in fam) + " |")
    lines.append("| House seats, mean | " + " | ".join(f"{cur['seats_by_family'][f]['mean']:.1f}" + (f" ({pp(cur['seats_by_family'][f]['mean'] - prev['seats_by_family'][f]['mean'])})" if prev else "") for f in fam) + " |")
    if "senate" in cur:
        lines.append("| Senate chamber, mean | " + " | ".join(f"{cur['senate']['chamber_seats'][f]['mean']:.1f}" for f in fam) + " |")
    p = cur["probabilities"]
    lines += ["", f"No majority {_prob(p['no_majority'])}; most seats: " +
              ", ".join(f"{FAM_LABEL[f]} {_prob(v)}" for f, v in p["most_seats"].items() if v >= 0.01) + "."]
    return "\n".join(lines) + "\n"
