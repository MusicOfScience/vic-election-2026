"""Count-model check on observed primaries (no vote-share modelling).

Feeds each district's actual candidate first preferences into a count model and
compares the final pair, 2CP and winner with the official outcome.  Used on
historical cycles to choose the count design; 2026 is scored once at the end.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .cycles import _candidates, _FAMILY_LABEL
from ...groups import GROUPS, FAMILY_OF
from ...simulate import _candidate_irv, _family_irv, PROD_FAMILIES
from vicforecast.forecast_2026 import PREFERENCE_PRIOR


def check(model_root, year: int, L: np.ndarray | None, families=("ALP", "LIB_NAT", "GRN", "OTH_IND")) -> dict:
    from pathlib import Path
    m = Path(model_root)
    c = _candidates(m, year)
    fp = pd.read_csv(m / f"data/processed/vec_{year}_assembly_final_pairs.csv").set_index("district_id")
    gi = {g: i for i, g in enumerate(GROUPS)}
    fam = list(families)
    idx = [PROD_FAMILIES.index(f) for f in fam]
    prior = PREFERENCE_PRIOR[np.ix_(idx, idx)]; prior = prior / prior.sum(axis=1, keepdims=True)
    wins = pair_hit = pair_n = 0; err = []; n = 0
    for did, grp in c.groupby("district_id"):
        if did not in fp.index:
            continue
        row = fp.loc[did]
        winner = _FAMILY_LABEL.get(row.elected_party_family, "OTH_IND")
        winner = winner if winner in fam else "OTH_IND"
        v = grp.first_preference_votes.to_numpy(float); v /= v.sum()
        groups = grp.group.to_numpy()
        if L is None:  # production family count
            fv = np.zeros(len(fam))
            for g, x in zip(groups, v):
                f = FAMILY_OF[g]; fv[fam.index(f if f in fam else "OTH_IND")] += x
            w, pair, t = _family_irv(fv, prior)
            fa, fb = fam[pair[0]], fam[pair[1]]
        else:
            a, b, t = _candidate_irv(v, np.array([gi[g] for g in groups]), L)
            fa, fb = FAMILY_OF[groups[a]], FAMILY_OF[groups[b]]
            fa = fa if fa in fam else "OTH_IND"; fb = fb if fb in fam else "OTH_IND"
        n += 1; wins += fa == winner
        if pd.notna(row.finalist_1_votes):
            A = _FAMILY_LABEL.get(row.finalist_1_party_family); B = _FAMILY_LABEL.get(row.finalist_2_party_family)
            A = A if A in fam else "OTH_IND"; B = B if B in fam else "OTH_IND"
            pair_n += 1
            if {fa, fb} == {A, B} and A != B:
                pair_hit += 1
                share_a = row.finalist_1_votes / (row.finalist_1_votes + row.finalist_2_votes) * 100
                err.append((t * 100 if fa == A else 100 - t * 100) - share_a)
    return {"year": year, "winner_accuracy": round(wins / n, 3), "final_pair_accuracy": round(pair_hit / pair_n, 3) if pair_n else None,
            "tcp_mae": round(float(np.mean(np.abs(err))), 2) if err else None, "tcp_bias": round(float(np.mean(err)), 2) if err else None, "districts": n, "pairs": pair_n}
