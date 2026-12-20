"""Bookkeeping for the dated NSW 2027 runs: input fingerprints, the run history and the frozen final run.

* ``inputs_sha256`` fingerprints everything a run reads: the git-tracked files under the NSW and
  shared data folders (dated forecast outputs excluded), the engine code and the VIC calibration
  file the spatial spread borrows. Two runs with the same fingerprint differ only by cutoff date.
* ``history`` is rebuilt from the dated run files each time, so it can never drift from them.
* The frozen final run is written to ``final/`` with a manifest of SHA-256 hashes of every input
  and of the output. ``verify_freeze`` re-hashes them; the test suite runs it once the freeze exists.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

RUN_DIR = "data/nsw/forecast/2027"
FINAL_DIR = RUN_DIR + "/final"
# The last day polls can be admitted: the plan's freeze rule (docs/NSW_2027_PLAN.md section 5).
FREEZE_DEADLINE = date(2027, 3, 12)
INPUT_ROOTS = ("data/nsw", "data/shared", "model/src/elections_engine", "model/jurisdictions/nsw.yml",
               "model/data/engine_v2/staged_run/2026.json")
# Bookkeeping code is excluded: it cannot change a forecast.
EXCLUDE = (RUN_DIR + "/", "model/src/elections_engine/jurisdictions/nsw/runs.py")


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
    runs = []
    for p in sorted((Path(repo_root) / RUN_DIR).glob("????-??-??.json")):
        runs.append(json.loads(p.read_text()))
    return runs


def latest_run(repo_root) -> dict | None:
    runs = dated_runs(repo_root)
    return runs[-1] if runs else None


def _row(r: dict) -> dict:
    fam = list(r["statewide_pct"])
    return {"cutoff": r["cutoff"], "polls_used": r["polls_used"], "latest_poll": r["latest_poll"],
            "inputs_sha256": r.get("inputs_sha256"),
            "vote": {f: r["statewide_pct"][f]["centre"] for f in fam},
            "seats": {f: r["seats_by_family"][f]["mean"] for f in fam},
            "alp_majority": r["probabilities"]["alp_majority"], "no_majority": r["probabilities"]["no_majority"],
            "coalition_majority": r["probabilities"]["coalition_majority"]}


def history(repo_root) -> list[dict]:
    return [_row(r) for r in dated_runs(repo_root)]


def frozen(repo_root) -> bool:
    return (Path(repo_root) / FINAL_DIR / "manifest.json").exists()


def write_freeze(repo_root, out: dict, text: str) -> Path:
    """Write the frozen final run and its manifest. Refuses a cutoff after the freeze deadline or a second freeze."""
    root = Path(repo_root)
    cutoff = date.fromisoformat(out["cutoff"])
    if cutoff > FREEZE_DEADLINE:
        raise SystemExit(f"refusing to freeze: cutoff {cutoff} is after the {FREEZE_DEADLINE} deadline")
    if frozen(root):
        raise SystemExit("refusing to freeze: a frozen final run already exists")
    d = root / FINAL_DIR
    d.mkdir(parents=True, exist_ok=True)
    (d / "forecast.json").write_text(text)
    files = input_files(root)
    manifest = {
        "election": "nsw-2027", "cutoff": out["cutoff"], "sims": out["sims"], "seed": out["seed"],
        "frozen_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "deadline": f"{FREEZE_DEADLINE.isoformat()} 23:59 AEDT",
        "inputs_sha256": out["inputs_sha256"],
        "output": {"path": FINAL_DIR + "/forecast.json", "sha256": file_sha256(d / "forecast.json")},
        "inputs": {f: file_sha256(root / f) for f in files},
    }
    (d / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return d / "manifest.json"


def verify_freeze(repo_root) -> list[str]:
    """Paths whose current hash differs from the frozen manifest (empty when nothing changed)."""
    root = Path(repo_root)
    m = json.loads((root / FINAL_DIR / "manifest.json").read_text())
    bad = [p for p, h in m["inputs"].items() if not (root / p).is_file() or file_sha256(root / p) != h]
    if file_sha256(root / m["output"]["path"]) != m["output"]["sha256"]:
        bad.append(m["output"]["path"])
    return bad


def _pp(x) -> str:
    return f"{x:+.1f}"


def _prob(x: float) -> str:
    return "<1%" if 0 < x < 0.005 else (">99%" if 0.995 <= x < 1 else f"{round(100 * x)}%")


def change_summary(prev: dict | None, cur: dict, polls) -> str:
    """Markdown for the weekly pull request: new polls since the previous run and what moved."""
    fam = list(cur["statewide_pct"])
    label = {"ALP": "Labor", "LIB_NAT": "Coalition", "ONP": "One Nation", "GRN": "Greens", "OTH_IND": "Ind/Other"}
    lines = [f"Run of {cur['cutoff']}: {cur['polls_used']} polls to {cur['latest_poll']}, {cur['sims']:,} simulations.", ""]
    if prev is not None:
        added = cur["polls_used"] - prev["polls_used"]
        new = polls[polls.date > prev["latest_poll"]]
        lines.append(f"**Polls admitted:** {prev['polls_used']} at the run of {prev['cutoff']}, {cur['polls_used']} now.")
        for r in new.itertuples():
            lines.append(f"- {r.date.date()} {r.pollster}: " + ", ".join(f"{label[f]} {getattr(r, f):.0f}" for f in fam))
        if added > len(new):
            lines.append(f"- {added - len(new)} added with fieldwork ending on or before {prev['latest_poll']}.")
        if prev.get("inputs_sha256") and prev["inputs_sha256"] == cur.get("inputs_sha256"):
            lines.append("- Inputs are unchanged; only the cutoff date moved.")
        lines.append("")
    lines.append("| | " + " | ".join(label[f] for f in fam) + " |")
    lines.append("|---|" + "---|" * len(fam))
    lines.append("| Vote % | " + " | ".join(f"{cur['statewide_pct'][f]['centre']:.1f}" + (f" ({_pp(cur['statewide_pct'][f]['centre'] - prev['statewide_pct'][f]['centre'])})" if prev else "") for f in fam) + " |")
    lines.append("| Seats, mean | " + " | ".join(f"{cur['seats_by_family'][f]['mean']:.1f}" + (f" ({_pp(cur['seats_by_family'][f]['mean'] - prev['seats_by_family'][f]['mean'])})" if prev else "") for f in fam) + " |")
    p = cur["probabilities"]
    lines.append("")
    tail = f" (was {_prob(prev['probabilities']['alp_majority'])})" if prev else ""
    lines.append(f"Labor majority {_prob(p['alp_majority'])}{tail}, no majority {_prob(p['no_majority'])}, "
                 f"Coalition majority {_prob(p['coalition_majority'])}.")
    return "\n".join(lines) + "\n"
