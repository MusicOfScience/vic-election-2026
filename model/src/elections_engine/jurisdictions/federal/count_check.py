"""Federal House count-model check on observed first preferences.

Feeds each division's actual candidate first preferences into the engine's full-preference
count (``simulate.candidate_count``, no exhaustion) and compares the final pair, the winner
and the winner's two-candidate share with the AEC count. This isolates the count (flows)
from the vote-share model, as the NSW and VIC count checks do.

Blind setting: each state's flows are fitted on that state's AEC flow tables from the
previous federal election (2022 uses 2019; 2025 uses 2022). The ``same_year`` setting
fits on the election's own tables (not blind) to show how much is lost to flow change.

Three flow sources: ``state_tables`` (each state's AEC TCP/TPP flow tables), ``national_tables``
(the same tables summed over states) and ``full_counts`` (every exclusion in the AEC
distributions of preferences, fitted with ``state_flows.fit_state_flows``). Only the full counts
see what Coalition voters do when Labor and One Nation are left (e.g. Hunter 2025), which the
flow tables almost never show.

    PYTHONPATH=src python3 -m elections_engine.jurisdictions.federal.count_check   # from model/
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ...flows import affinity_matrix, fit_spatial_flows
from ...groups import GROUPS
from ...simulate import candidate_count
from ...state_flows import fit_state_flows
from . import results as R

REPO = Path(__file__).resolve().parents[5]
FLOWS = REPO / "data" / "federal" / "aec_flows"
PREVIOUS = {2022: 2019, 2025: 2022}
GI = {g: i for i, g in enumerate(GROUPS)}


def state_affinity(year: int, flow_root: Path = FLOWS) -> dict[str, np.ndarray]:
    out = {}
    for st in R.STATES:
        params = fit_spatial_flows(flow_root / st.lower(), year, state=st.lower())
        out[st] = affinity_matrix(params)
    return out


def national_affinity(year: int, flow_root: Path = FLOWS) -> dict[str, np.ndarray]:
    L = affinity_matrix(fit_spatial_flows(flow_root / "aus", year, state="aus"))
    return {st: L for st in R.STATES}


_FULL = {}


def full_count_params(repo_root, year: int) -> dict:
    """Flows fitted to every exclusion in the AEC distributions of preferences of ``year`` (cached)."""
    if year not in _FULL:
        _FULL[year] = fit_state_flows(R.transfers(repo_root, year))
    return _FULL[year]


def full_count_affinity(year: int, repo_root=REPO) -> dict[str, np.ndarray]:
    L = affinity_matrix(full_count_params(repo_root, year))
    return {st: L for st in R.STATES}


SOURCES = {"state_tables": state_affinity, "national_tables": national_affinity, "full_counts": full_count_affinity}


def run(repo_root=REPO, year: int = 2025, flow_year: int | None = None, source: str = "state_tables") -> pd.DataFrame:
    flow_year = flow_year or PREVIOUS[year]
    L = SOURCES[source](flow_year)
    fp = R.first_prefs(repo_root, year)
    pairs = R.final_pairs(repo_root, year).set_index("DivisionID")
    rows = []
    for did, g in fp.groupby("DivisionID", sort=True):
        st = g.StateAb.iloc[0]
        shares = (g.votes / g.votes.sum()).to_numpy()
        groups = np.array([GI[x] for x in g.group])
        a, b, tcp, _ = candidate_count(shares, groups, L[st])
        ids = g.CandidateID.to_numpy()
        act = pairs.loc[did]
        pred_pair = {int(ids[a]), int(ids[b])}
        act_pair = {int(act.winner_id), int(act.runner_id)}
        won = int(ids[a]) == int(act.winner_id)
        # predicted 2CP for the actual winner when the pair is right
        w2cp = 100 * (tcp if int(ids[a]) == int(act.winner_id) else 1 - tcp) if pred_pair == act_pair else np.nan
        rows.append({"year": year, "flow_year": flow_year, "StateAb": st, "DivisionNm": g.DivisionNm.iloc[0],
                     "actual_winner_group": act.winner_group, "actual_runner_group": act.runner_group,
                     "pred_winner_group": g.group.iloc[a], "pred_runner_group": g.group.iloc[b],
                     "pair_right": pred_pair == act_pair, "winner_right": won,
                     "actual_winner_2cp": act.winner_2cp, "pred_winner_2cp": w2cp})
    return pd.DataFrame(rows)


def summarise(df: pd.DataFrame) -> dict:
    ok = df.dropna(subset=["pred_winner_2cp"])
    err = ok.pred_winner_2cp - ok.actual_winner_2cp
    return {"divisions": int(len(df)), "pair_right": int(df.pair_right.sum()), "winner_right": int(df.winner_right.sum()),
            "tcp_mae": round(float(err.abs().mean()), 2), "tcp_bias": round(float(err.mean()), 2),
            "winner_misses": [f"{r.DivisionNm} ({r.StateAb}): {r.actual_winner_group} won, count gave {r.pred_winner_group}"
                              for r in df[~df.winner_right].itertuples()]}


def main(out: Path = REPO / "data" / "federal" / "backtests" / "count_check.json") -> dict:
    res = {}
    for year in (2022, 2025):
        for src in SOURCES:
            res[f"{year}_blind_{src}"] = summarise(run(REPO, year, source=src))
        res[f"{year}_same_year_state_tables"] = summarise(run(REPO, year, flow_year=year))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2) + "\n")
    return res


if __name__ == "__main__":
    for k, v in main().items():
        print(k, {x: v[x] for x in ("divisions", "pair_right", "winner_right", "tcp_mae", "tcp_bias")})
        for m in v["winner_misses"]:
            print("   ", m)
