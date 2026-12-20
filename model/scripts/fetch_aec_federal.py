"""Download the AEC federal results files used by the federal forecast.

Saves each file exactly as the AEC serves it (first line is the AEC's generation
stamp) under data/federal/aec/<year>/ and writes manifest.json with the source
URL, size and SHA-256 of every file.

    python3 model/scripts/fetch_aec_federal.py            # 2016, 2019, 2022 and 2025
    python3 model/scripts/fetch_aec_federal.py --years 2025

Source: results.aec.gov.au (c) Commonwealth of Australia (AEC), CC BY 4.0.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

EVENTS = {2016: 20499, 2019: 24310, 2022: 27966, 2025: 31496}
FILES = (
    "HouseCandidatesDownload",
    "HouseMembersElectedDownload",
    "HouseFirstPrefsByCandidateByVoteTypeDownload",
    "HouseTcpByCandidateByVoteTypeDownload",
    "HouseTppByDivisionDownload",
    "HouseTcpFlowByStateByPartyDownload",
    "HouseTppFlowByStateByPartyDownload",
    "HouseDopByDivisionDownload",
    "GeneralEnrolmentByDivisionDownload",
    "SenateCandidatesDownload",
    "SenateSenatorsElectedDownload",
    "SenateFirstPrefsByStateByGroupByVoteTypeDownload",
    "SenateFirstPrefsByDivisionByVoteTypeDownload",
)
REPO = Path(__file__).resolve().parents[2]


def fetch(year: int, out_root: Path) -> dict:
    event = EVENTS[year]
    out = out_root / str(year)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"year": year, "event": event, "licence": "CC BY 4.0, (c) Commonwealth of Australia (AEC)", "files": {}}
    for name in FILES:
        url = f"https://results.aec.gov.au/{event}/Website/Downloads/{name}-{event}.csv"
        with urllib.request.urlopen(url, timeout=300) as r:
            body = r.read()
        path = out / f"{name}.csv"
        path.write_bytes(body)
        stamp = body.split(b"\n", 1)[0].decode("utf-8", "replace").strip()
        manifest["files"][path.name] = {"url": url, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                                        "aec_stamp": stamp}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=sorted(EVENTS))
    ap.add_argument("--out", type=Path, default=REPO / "data/federal/aec")
    args = ap.parse_args()
    for y in args.years:
        m = fetch(y, args.out)
        print(y, len(m["files"]), "files")


if __name__ == "__main__":
    main()
