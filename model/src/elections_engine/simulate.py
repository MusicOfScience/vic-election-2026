"""Single simulation engine for every cycle and every stage of the staged run.

Stages switch components through ``config`` only:

* poll layer: ``poll.mode`` = "v1" (the 2026 production latent average) or "v2"
  (recency average plus a calibrated total-error term, optional trend)
* spatial layer: ``spatial`` shock sizes per family and an incumbency term
* count: ``count.mode`` = "family" (production five-family IRV with the hand
  prior) or "candidate" (every nominated candidate, origin-tracked IRV with
  spatial-choice flows fitted to prior federal flows)
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

from .cycle import Cycle
from .groups import GROUPS, FAMILY_OF

PROD_FAMILIES = ("ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND")
LOCAL_LIMITS = {"ALP": 1.30, "LIB_NAT": 1.30, "ONP": 0.45, "GRN": 1.20, "OTH_IND": 1.20}
DEFAULT_GROUP_SHARE = {"ALP": .35, "LIB": .38, "NAT": .38, "ONP": .05, "GRN": .11, "VS": .03, "RMIN": .025, "LMIN": .025, "IND": .03}


def require_supported(rules) -> None:
    """Refuse cycles whose counting rules this engine does not model."""
    pref = rules.assembly["preferences"]
    if pref == "compulsory":
        return
    if pref == "optional" and rules.assembly.get("exhaustion_per_transfer") == "fitted":
        return
    raise NotImplementedError(f"{rules.id}: {pref} preferences need fitted exhaustion rates (exhaustion_per_transfer: fitted)")


# --------------------------------------------------------------------------- polls
def _alr(v):
    v = np.clip(v, 1e-6, None)
    return np.log(v[..., :-1] / v[..., -1:])


def _ialr(y):
    e = np.exp(np.clip(y, -30, 30))
    full = np.concatenate([e, np.ones((*e.shape[:-1], 1))], axis=-1)
    return full / full.sum(axis=-1, keepdims=True)


def poll_draws(cyc: Cycle, cfg: dict, draws: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Return (central composition, draws) as fractions over cyc.families."""
    p = cfg.get("poll", {})
    fam = list(cyc.families)
    polls = cyc.polls
    cutoff = pd.Timestamp(cyc.cutoff)
    polls = polls[polls.date <= cutoff]
    y = _alr(polls[fam].to_numpy(float) / 100.0)
    age = (cutoff - polls.date).dt.days.to_numpy(float)
    hl = float(p.get("half_life", 45.0))
    w = np.minimum(polls.n.to_numpy(float), 2500.0) * 0.5 ** (age / hl)
    houses = polls.pollster.astype(str).to_numpy()
    centre = np.average(y, axis=0, weights=w)
    effects = {h: np.zeros(y.shape[1]) for h in set(houses)}
    for _ in range(12):
        for h in effects:
            m = houses == h
            raw = np.average(y[m] - centre, axis=0, weights=w[m])
            effects[h] = raw * float(w[m].sum() / (w[m].sum() + 2400.0))
        corrected = np.vstack([r - effects[h] for r, h in zip(y, houses)])
        centre = np.average(corrected, axis=0, weights=w)
    if p.get("trend"):
        # Weighted local-linear trend, extrapolated to polling day and damped.
        t = -age
        tc = np.average(t, weights=w)
        slope = (np.sum(w[:, None] * (t - tc)[:, None] * (corrected - centre), axis=0) /
                 max(np.sum(w * (t - tc) ** 2), 1e-9))
        centre = centre + float(p.get("trend_damping", 0.5)) * slope * (0 - tc)
    mode = p.get("mode", "v1")
    if mode == "v1":
        resid = corrected - centre
        cov = np.cov(resid, rowvar=False, aweights=w, ddof=0) if len(y) > 1 else np.zeros((y.shape[1],) * 2)
        cov = cov / max(w.sum() / 1000.0, 1.0) + np.eye(y.shape[1]) * float(p.get("floor", 0.035)) ** 2
        vals, vecs = np.linalg.eigh(cov)
        cov = (vecs * np.maximum(vals, 1e-8)) @ vecs.T
        d = _ialr(rng.multivariate_normal(centre, cov, size=draws))
        return _ialr(centre[None])[0], d
    # v2: total error in share space, calibrated in percentage points.
    c = _ialr(centre[None])[0]
    sd = np.array([float(p["error_sd"].get(f, p["error_sd"].get("default", 2.0))) for f in fam]) / 100.0
    corr = np.eye(len(fam))
    rho = float(p.get("rho_alp_coalition", 0.0))
    if "ALP" in fam and "LIB_NAT" in fam:
        i, j = fam.index("ALP"), fam.index("LIB_NAT"); corr[i, j] = corr[j, i] = rho
    S = corr * np.outer(sd, sd)
    e = rng.multivariate_normal(np.zeros(len(fam)), S, size=draws)
    d = np.clip(c[None, :] + e, 0.002, None)
    d /= d.sum(axis=1, keepdims=True)
    return c, d


def shift_to(draws: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Recentre draws on ``target`` (oracle statewide vote) while keeping their spread."""
    y = _alr(draws); t = _alr(np.asarray(target)[None])
    return _ialr(y - y.mean(axis=0) + t)


# ------------------------------------------------------------------------- spatial
def local_pattern(cyc: Cycle, cfg: dict) -> np.ndarray:
    fam = list(cyc.families)
    d = cyc.districts
    base = d.loc[:, fam].to_numpy(float)
    wts = d.enrolled_electors.to_numpy(float)
    anchor = (base * wts[:, None]).sum(0) / wts.sum()
    lp = np.log(np.clip(base, .002, None) / np.clip(anchor, .002, None))
    lim = np.array([LOCAL_LIMITS[f] for f in fam])
    lp = np.clip(lp, -lim, lim)
    if "ONP" in fam and "onp_local_log" in d:
        lp[:, fam.index("ONP")] = d.onp_local_log.to_numpy(float)
    g = fam.index("GRN")
    lp[:, g] = np.clip(lp[:, g] * float(cfg.get("spatial", {}).get("grn_local_coef", 1.28)), -1.5, 1.5)
    lp = lp * float(cfg.get("spatial", {}).get("local_coef", 1.0))
    # Optional per-division shifts from local information (state or seat polls), as ``lp_adj_<family>`` columns.
    for j, f in enumerate(fam):
        if f"lp_adj_{f}" in d:
            lp[:, j] += d[f"lp_adj_{f}"].to_numpy(float)
    return lp


def _sd_vector(value, fam) -> np.ndarray:
    if isinstance(value, dict):
        return np.array([float(value.get(f, value.get("default", 0.1))) for f in fam])
    return np.full(len(fam), float(value))


# --------------------------------------------------------------------------- count
def _family_irv(primary: np.ndarray, pref: np.ndarray) -> tuple[int, tuple[int, int], float]:
    votes = primary.copy(); cont = set(range(len(primary)))
    while len(cont) > 2:
        s = min(cont, key=lambda x: (votes[x], x)); cont.remove(s); dst = sorted(cont)
        pr = pref[s, dst]; pr = pr / pr.sum(); votes[dst] += votes[s] * pr; votes[s] = 0.0
    a, b = sorted(cont, key=lambda x: votes[x], reverse=True)
    return a, (a, b), votes[a] / (votes[a] + votes[b])


def _candidate_irv(shares: np.ndarray, groups: np.ndarray, L: np.ndarray,
                   exhaustion: np.ndarray | None = None) -> tuple[int, int, float]:
    """Origin-tracked IRV. shares: per candidate; groups: group index per candidate.

    V[c, o] holds votes now with candidate c that started with a group-o voter.
    A ballot moving on goes to continuing candidate k with weight exp(L[o, group(k)]).
    ``exhaustion`` (optional preferential voting) is, per origin group, the share of
    ballots that stop at each transfer; ``None`` means compulsory preferences.
    """
    a, b, tcp, _ = candidate_count(shares, groups, L, exhaustion)
    return a, b, tcp


def candidate_count(shares: np.ndarray, groups: np.ndarray, L: np.ndarray,
                    exhaustion: np.ndarray | None = None) -> tuple[int, int, float, float]:
    """As ``_candidate_irv``, also returning the share of ballots still live in the final pair."""
    n = len(shares)
    G = L.shape[0]
    V = np.zeros((n, G))
    V[np.arange(n), groups] = shares
    cont = list(range(n))
    while len(cont) > 2:
        tot = V[cont].sum(axis=1)
        s = cont[int(np.argmin(tot))]
        cont.remove(s)
        W = np.exp(L[:, groups[cont]])           # G x k
        W /= W.sum(axis=1, keepdims=True)
        moving = V[s] if exhaustion is None else V[s] * (1.0 - exhaustion)
        V[cont] += (moving[:, None] * W).T
        V[s] = 0.0
    tot = V[cont].sum(axis=1)
    a, b = (cont[0], cont[1]) if tot[0] >= tot[1] else (cont[1], cont[0])
    live = float(V[a].sum() + V[b].sum())
    return a, b, float(V[a].sum() / live), live / float(np.sum(shares))


@dataclass
class Result:
    families: tuple
    district_ids: list
    win: np.ndarray            # D x F probability
    primary: np.ndarray        # D x F mean share
    chamber: np.ndarray        # S x F seats
    pair_counts: list          # per district: {frozenset(fams): [count, sum 2cp for first-sorted fam]}
    state_draws: np.ndarray
    state_centre: np.ndarray
    exhausted: np.ndarray | None = None  # D: mean share of ballots exhausted by the final pair (optional preferences)


def _ballot_tables(cyc: Cycle, cfg: dict):
    """Per district: candidate group indices, family index per candidate, within-family weights."""
    fam = list(cyc.families)
    gi = {g: i for i, g in enumerate(GROUPS)}
    out = {}
    names = dict(zip(cyc.districts.district_id, cyc.districts.district_name.str.lower()))
    explicit = "weight" in cyc.ballot.columns   # a loader may give within-family weights directly
    for did, grp in cyc.ballot.groupby("district_id"):
        groups = grp.group.to_numpy()
        famidx = np.array([fam.index(FAMILY_OF[g]) if FAMILY_OF[g] in fam else fam.index("OTH_IND") for g in groups])
        if "ONP" not in fam:
            famidx = np.array([fam.index("OTH_IND") if g == "ONP" else f for g, f in zip(groups, famidx)])
        wts = []
        for g in (() if explicit else groups):
            mean = cyc.group_priors.get(g, DEFAULT_GROUP_SHARE[g])
            prior = cyc.district_group_priors.get((names.get(did, ""), g))
            wts.append(0.5 * prior + 0.5 * mean if (prior is not None and g != "IND") else mean)
        wts = grp.weight.to_numpy(float).copy() if explicit else np.asarray(wts, float)
        for f in set(famidx):  # normalise within family
            m = famidx == f
            wts[m] = wts[m] / wts[m].sum()
        out[did] = (np.array([gi[g] for g in groups]), famidx, wts)
    return out


def simulate(cyc: Cycle, cfg: dict, *, sims: int = 2000, seed: int = 20260826, oracle_state: np.ndarray | None = None,
             flow_affinity: np.ndarray | None = None, exhaustion: np.ndarray | None = None) -> Result:
    """``exhaustion`` (per group, optional preferential voting) is passed to the candidate count; None = compulsory."""
    rng = np.random.default_rng(seed)
    fam = list(cyc.families); F = len(fam)
    centre, draws = poll_draws(cyc, cfg, sims, rng)
    if oracle_state is not None:
        draws = shift_to(draws, oracle_state)
        centre = np.asarray(oracle_state)
    d = cyc.districts.reset_index(drop=True)
    D = len(d)
    lp = local_pattern(cyc, cfg)
    sp = cfg.get("spatial", {})
    rsd = _sd_vector(sp.get("region_sd", 0.052), fam)
    dsd = _sd_vector(sp.get("district_sd", 0.145), fam)
    inc = np.zeros((D, F))
    for f, beta in (sp.get("incumbency") or {}).items():
        if f in fam:
            inc[:, fam.index(f)] = beta * (d.incumbent.to_numpy() == f)
    # Personal vote: in seats a family holds, its share follows only ``retention`` of the
    # statewide log change (1 = full swing, the default; used for sitting independents).
    pv = []
    for pf, rho in (sp.get("personal_vote") or {}).items():
        if pf in fam:
            j = fam.index(pf)
            w_ = d.enrolled_electors.to_numpy(float)
            anchor_j = float((d[pf].to_numpy(float) * w_).sum() / w_.sum())
            pv.append((j, (d.incumbent.to_numpy() == pf).astype(float), 1.0 - float(rho), np.log(anchor_j)))
    regions = sorted(d.region_name.unique()); ri = {r: i for i, r in enumerate(regions)}
    dr = d.region_name.map(ri).to_numpy()
    count = cfg.get("count", {"mode": "family"})
    ballots = _ballot_tables(cyc, cfg) if count.get("mode") == "candidate" else None
    if count.get("mode") == "family":
        idx = [PROD_FAMILIES.index(f) for f in fam]
        prior = cyc.preference_prior[np.ix_(idx, idx)]
        prior = prior / prior.sum(axis=1, keepdims=True)
    win = np.zeros((D, F)); psum = np.zeros((D, F)); chamber = np.zeros((sims, F), int)
    pairs = [dict() for _ in range(D)]
    exhausted = np.zeros(D)
    mask = None
    if ballots is not None:
        mask = np.zeros((D, F), bool)
        for k, did in enumerate(d.district_id):
            mask[k, list(set(ballots[did][1]))] = True
    for s in range(sims):
        st = draws[s]
        lg = (np.log(np.clip(st, 1e-6, None)) + lp + inc
              + rng.normal(0, 1, (len(regions), F))[dr] * rsd + rng.normal(0, 1, (D, F)) * dsd)
        for j, held, k, log_anchor in pv:
            lg[:, j] += held * k * (log_anchor - np.log(max(st[j], 1e-6)))
        if mask is not None:
            lg = np.where(mask, lg, -np.inf)
        pr = np.exp(lg - lg.max(axis=1, keepdims=True)); pr /= pr.sum(axis=1, keepdims=True)
        psum += pr
        if count.get("mode") == "family":
            pref = np.vstack([rng.dirichlet(np.maximum(r * float(count.get("concentration", 72)), .02)) for r in prior])
            for k in range(D):
                w, pair, tcp = _family_irv(pr[k], pref)
                win[k, w] += 1; chamber[s, w] += 1
                key = frozenset(pair); first = min(pair)
                rec = pairs[k].setdefault(key, [0, 0.0]); rec[0] += 1; rec[1] += tcp if w == first else 1 - tcp
        else:
            Ls = flow_affinity + rng.normal(0, float(count.get("state_noise", 0.25)), flow_affinity.shape)
            dn = float(count.get("district_noise", 0.25))
            for k, did in enumerate(d.district_id):
                g, fi, wt = ballots[did]
                shares = pr[k, fi] * wt
                L = Ls + rng.normal(0, dn, Ls.shape) if dn > 0 else Ls
                a, b, tcp, live = candidate_count(shares, g, L, exhaustion)
                exhausted[k] += 1.0 - live
                fa, fb = fi[a], fi[b]
                win[k, fa] += 1; chamber[s, fa] += 1
                key = frozenset({fa, fb}); first = min(fa, fb)
                if fa == fb:
                    tcp = 1.0
                rec = pairs[k].setdefault(key, [0, 0.0]); rec[0] += 1; rec[1] += tcp if fa == first else 1 - tcp
    return Result(tuple(fam), list(d.district_id), win / sims, psum / sims, chamber, pairs, draws, centre,
                  exhausted / sims if ballots is not None else None)
