"""Per-state AEC preference flow tables, written from the AEC national downloads.

The flow fitter (``elections_engine.flows``) reads one TPP and one TCP table per state and
year in the layout of the AEC website's state flow pages (``<year>_tpp_<state>.csv``,
``<year>_tcp_<state>.csv``). The NSW tables in ``data/shared/aec_flows/nsw`` were
transcribed from those pages for the NSW forecast and are left as they are. This module
writes the same tables for every state, NSW included, into ``data/federal/aec_flows`` from
the AEC CSV downloads (HouseTcpFlowByStateByParty, HouseTppFlowByStateByParty). The tests
check that the NSW 2022 and 2025 tables give the same flow observations as the transcribed
ones (the transcriptions dropped commas from party names and one row, nothing else).

    python3 -m elections_engine.jurisdictions.federal.flows   # from model/, with src on the path
"""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from . import results as R

REPO = Path(__file__).resolve().parents[5]
FLOW_ROOT = REPO / "data" / "federal" / "aec_flows"


def _fmt_pct(x: float) -> str:
    return f"{float(x):.2f}"


def tcp_table(repo_root, year: int, state: str) -> list[list[str]]:
    f = R.read(repo_root, year, "HouseTcpFlowByStateByPartyDownload")
    f = f[f.State == state]
    dests = f.drop_duplicates("ToPartyGroupNm").sort_values("ToPartyOrderOfAppearance")
    dest_names = list(dests.ToPartyGroupNm)
    header = ["Party"] + [c for n in dest_names for c in (f"{n} Votes", f"{n} %")]
    rows = [header]
    for src, g in f.sort_values(["FromPartyOrderOfAppearance"]).groupby("FromPartyOrderOfAppearance", sort=True):
        by = g.set_index("ToPartyGroupNm")
        row = [g.FromPartyGroupNm.iloc[0]]
        for n in dest_names:
            v = by.loc[n] if n in by.index else None
            row += ([str(int(v.TransferVotes)), _fmt_pct(v.TransferPercentage)] if v is not None else ["0", "0.00"])
        rows.append(row)
    return rows


def tpp_table(repo_root, year: int, state: str) -> list[list[str]]:
    f = R.read(repo_root, year, "HouseTppFlowByStateByPartyDownload")
    f = f[f.StateAb == state]
    alp_v = [c for c in f.columns if c.startswith("Australian Labor Party") and c.endswith("Votes")][0]
    alp_p = [c for c in f.columns if c.startswith("Australian Labor Party") and c.endswith("Percentage")][0]
    co_v = [c for c in f.columns if c.startswith("Liberal/National Coalition") and c.endswith("Votes")][0]
    co_p = [c for c in f.columns if c.startswith("Liberal/National Coalition") and c.endswith("Percentage")][0]
    rows = [["Party", "Australian Labor Party Votes", "Australian Labor Party %",
             "Liberal/National Coalition Votes", "Liberal/National Coalition %"]]
    for _, r in f.iterrows():
        rows.append([r.PartyNm, str(int(r[alp_v])), _fmt_pct(r[alp_p]), str(int(r[co_v])), _fmt_pct(r[co_p])])
    return rows


def write_all(repo_root=REPO, years=R.YEARS, states=R.STATES, out_root: Path | None = None) -> list[Path]:
    out_root = Path(out_root) if out_root else Path(repo_root) / "data" / "federal" / "aec_flows"
    written = []
    for state in states:
        d = out_root / state.lower()
        d.mkdir(parents=True, exist_ok=True)
        for year in years:
            for kind, fn in (("tcp", tcp_table), ("tpp", tpp_table)):
                path = d / f"{year}_{kind}_{state.lower()}.csv"
                with path.open("w", newline="") as fh:
                    csv.writer(fh, lineterminator="\n").writerows(fn(repo_root, year, state))
                written.append(path)
    return written


if __name__ == "__main__":
    for p in write_all():
        print(p.relative_to(REPO))
