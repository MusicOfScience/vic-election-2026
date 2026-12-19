"""NSW count-model check on observed first preferences.

Feeds each district's actual candidate first preferences into the preference
count and compares the final pair, the winner, the winner's two-candidate share
and the share of ballots exhausted with the NSWEC count. It isolates the count
rules (flows and optional-preference exhaustion) from the vote-share model.

Blind folds: flows and exhaustion are fitted only on NSW counts from earlier
elections (2019 uses 2015; 2023 uses 2015 and 2019). 2015 has no earlier NSW
count, so it is run leave-one-out on 2019 and 2023 and flagged as not blind.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ...flows import affinity_matrix, fit_spatial_flows
from ...groups import GROUPS
from ...rules import load_rules
from ...simulate import candidate_count
from ...state_flows import exhaustion_rates, exhaustion_vector, fit_state_flows
from . import results as R

TRAIN = {2015: (2019, 2023), 2019: (2015,), 2023: (2015, 2019), 2027: (2015, 2019, 2023)}
BLIND = {2015: False, 2019: True, 2023: True}


def fitted_inputs(repo_root, year: int) -> dict:
    """Flows and exhaustion available before ``year`` (as the TRAIN map defines)."""
    rules = load_rules("nsw")
    t = pd.concat([R.transfers(repo_root, y) for y in TRAIN[year]], ignore_index=True)
    fed = fit_spatial_flows(rules.flow_dir(R.data_root(repo_root).parent.parent / "model"), rules.federal_before(year),
                            state=rules.flows["state"])
    state = fit_state_flows(t)
    rates = exhaustion_rates(t)
    return {"federal": fed, "state": state, "exhaustion": rates, "train_years": list(TRAIN[year])}


def check(repo_root, year: int, L: np.ndarray, exhaustion: np.ndarray | None) -> dict:
    c = R.candidates(repo_root, year)
    fp = R.final_pairs(repo_root, year).set_index("slug")
    formal = R.turnout(repo_root, year).set_index("slug").formal_votes
    gi = {g: i for i, g in enumerate(GROUPS)}
    win = pair = 0; tcp_err = []; ex_err = []; n = 0
    for slug, g in c.groupby("slug"):
        a, b, tcp, live = candidate_count(g.first_preference_votes.to_numpy(float), np.array([gi[x] for x in g.group]), L, exhaustion)
        names = g.candidate.to_numpy()
        actual = fp.loc[slug]
        n += 1
        win += names[a] == actual.winner
        if {names[a], names[b]} == {actual.winner, actual.runner_up}:
            pair += 1
            model_winner_share = tcp if names[a] == actual.winner else 1 - tcp
            tcp_err.append(model_winner_share * 100 - actual.winner_tcp_pct)
        ex_err.append((1 - live) * 100 - actual.exhausted_votes / formal[slug] * 100)
    return {"year": year, "districts": n, "winner_accuracy": round(win / n, 4), "final_pair_accuracy": round(pair / n, 4),
            "tcp_mae": round(float(np.mean(np.abs(tcp_err))), 2), "tcp_bias": round(float(np.mean(tcp_err)), 2),
            "exhausted_mae_pct_formal": round(float(np.mean(np.abs(ex_err))), 2), "exhausted_bias_pct_formal": round(float(np.mean(ex_err)), 2)}


def run(repo_root, year: int) -> dict:
    fit = fitted_inputs(repo_root, year)
    Lf, Ls = affinity_matrix(fit["federal"]), affinity_matrix(fit["state"])
    e = exhaustion_vector(fit["exhaustion"])
    return {"year": year, "blind": BLIND[year], "train_years": fit["train_years"],
            "variants": {
                "V0_federal_flows_compulsory": check(repo_root, year, Lf, None),
                "V1_federal_flows_with_exhaustion": check(repo_root, year, Lf, e),
                "V2_state_flows_with_exhaustion": check(repo_root, year, Ls, e),
            },
            "exhaustion_rates": {k: round(v, 4) for k, v in fit["exhaustion"].items()},
            "state_flow_fit": {k: fit["state"][k] for k in ("positions", "appeal", "tau", "observations")}}
