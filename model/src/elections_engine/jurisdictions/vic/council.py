"""2026 Legislative Council under the 2026 rules (no group voting tickets).

Region family votes come from the same statewide draw as the Assembly and the
production regional pattern.  Stage S4 replaces the production count, which
treats every minor party as one pooled group, with:

* the registered groups on each region's ballot (VEC nominations, 11 Nov 2026);
* the Other/Independent family split across those groups by each party's 2022
  Council vote in the region (a small default for new groups);
* group-level STV, quota = formal/6, origin-tracked transfers using the same
  spatial-choice flows as the Assembly, and a per-transfer exhaustion rate
  reflecting the "number at least 5 above the line" rule.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from vicforecast.forecast_2026 import (COUNCIL_2022_TARGET, PREFERENCE_PRIOR, _count_group_stv, build_council_seed,
                             load_forecast_config)
from ...groups import FAMILY_OF, GROUPS, group_of
from ...rules import load_rules

FAM = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")


def _region_key(name: str) -> str:
    return name.lower().replace(" region", "").strip()


def council_inputs(model_root: Path, stage_model_dir: Path):
    cfg = load_forecast_config(stage_model_dir)
    seed = build_council_seed(stage_model_dir, cfg)
    groups = json.loads((Path(model_root).resolve().parent / "app/vec-council-groups-2026.review.json").read_text())["pages"]
    prior = pd.read_csv(model_root / "data/processed/vec_2022_council_candidate_primaries.csv")
    prior["group"] = prior.party_name.map(group_of)
    prior["key"] = prior.region_name.map(_region_key)
    by_party = prior.groupby(["key", "party_name"]).first_preference_votes.sum()
    party_share = by_party.div(prior.groupby("key").first_preference_votes.sum(), level=0)
    region_poll = pd.read_csv(stage_model_dir / cfg["council"]["regional_poll_path"]).set_index("region_name")
    return cfg, seed, groups, party_share, region_poll


def _ballot(region: str, groups: dict, party_share: pd.Series):
    rows = groups[region]["groups"] if region in groups else groups[region.replace(" Region", "")]["groups"]
    g_idx, fam_idx, weight = [], [], []
    key = _region_key(region)
    for _letter, label, _n in rows:
        g = "LIB" if "Liberal" in label else group_of(label if not label.startswith("Unnamed") else "")
        share = None
        for (k, party), v in party_share.items():
            if k == key and party and label and (party.lower()[:12] in label.lower() or label.lower()[:12] in party.lower()):
                share = float(v); break
        weight.append(share if share else 0.01)
        g_idx.append(GROUPS.index(g)); fam_idx.append(FAM.index(FAMILY_OF[g]))
    weight = np.asarray(weight); fam_idx = np.asarray(fam_idx)
    for f in set(fam_idx):
        m = fam_idx == f; weight[m] /= weight[m].sum()
    return np.asarray(g_idx), fam_idx, weight


def group_stv(shares: np.ndarray, groups: np.ndarray, L: np.ndarray, exhaustion: float, seats: int = 5, rules=None) -> np.ndarray:
    n = len(shares); G = L.shape[0]
    V = np.zeros((n, G)); V[np.arange(n), groups] = shares
    rules = rules or load_rules("vic")
    quota = rules.council_quota(shares.sum(), seats)
    won = np.zeros(n, int); cont = list(range(n))
    while won.sum() < seats and cont:
        tot = V[cont].sum(axis=1)
        if len(cont) <= seats - won.sum():
            for c in cont:
                won[c] += 1
            break
        top = int(np.argmax(tot))
        if tot[top] >= quota:
            c = cont[top]; won[c] += 1
            V[c] *= (tot[top] - quota) / tot[top]       # surplus stays with the group's next candidate
            continue
        s = cont[int(np.argmin(tot))]
        cont.remove(s)
        W = np.exp(L[:, groups[cont]]); W /= W.sum(axis=1, keepdims=True)
        V[cont] += (1 - exhaustion) * (V[s][:, None] * W).T
        V[s] = 0.0
    out = np.zeros(len(FAM), int)
    for c in range(n):
        out[FAM.index(FAMILY_OF[GROUPS[groups[c]]])] += won[c]
    return out


def simulate_council(model_root: Path, stage_model_dir: Path, state_draws: np.ndarray, *, mode: str, L: np.ndarray | None,
                     exhaustion: float | None = None, seed: int = 20260826) -> np.ndarray:
    """Return statewide Council seats per draw (S x 5) for families FAM."""
    rules = load_rules("vic")
    if exhaustion is None:
        exhaustion = float(rules.council["exhaustion_per_transfer"])
    seats_per_region = int(rules.council["seats_per_region"])
    cfg, seed_df, groups, party_share, region_poll = council_inputs(model_root, stage_model_dir)
    cc = cfg["council"]
    rng = np.random.default_rng(seed + 7)
    cbase = seed_df.loc[:, FAM].to_numpy(float)
    anchor = COUNCIL_2022_TARGET / 100.0
    lim = np.array([float(cc["local_logit_limits"][p]) for p in FAM])
    local = np.clip(np.log(np.clip(cbase, .002, None) / anchor), -lim, lim)
    rp = region_poll.loc[seed_df.region_name, list(FAM)].to_numpy(float) / 100.0
    central = state_draws.mean(axis=0)
    rpat = np.clip(np.log(np.clip(rp, .002, None) / np.clip(central, .002, None)), -float(cc["regional_poll_logit_limit"]), float(cc["regional_poll_logit_limit"]))
    ballots = [_ballot(r, groups, party_share) for r in seed_df.region_name]
    out = np.zeros((len(state_draws), len(FAM)), int)
    for s, st in enumerate(state_draws):
        for r in range(len(seed_df)):
            lg = np.log(np.clip(st, 1e-6, None)) + local[r] + float(cc["regional_poll_pattern_weight"]) * rpat[r] + rng.normal(0, float(cc["region_shock_sd"]), len(FAM))
            pr = np.exp(lg - lg.max()); pr /= pr.sum()
            if mode == "production":
                pref = np.vstack([rng.dirichlet(np.maximum(row * float(cc["preference_prior_concentration"]), .02)) for row in PREFERENCE_PRIOR])
                out[s] += _count_group_stv(pr, pref, float(cc["exhaustion_probability"]))
            else:
                g, fi, wt = ballots[r]
                Ls = L + rng.normal(0, 0.25, L.shape)
                out[s] += group_stv(pr[fi] * wt, g, Ls, exhaustion, seats_per_region, rules)
    return out
