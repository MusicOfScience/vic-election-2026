"""Federal House forecast and its walk-forward backtests (2022, 2025).

Configuration, fixed before the 2028 output was looked at:
* polls: the NSW 2027 settings (v2 recency average with house effects, damped trend), with the
  poll error widths the owner chose for VIC 2026.
* spatial: regions are states and territories, so each simulation draws a state swing on top of
  the national vote, then a division shock. Their sizes, and the incumbency term, are fitted on
  the federal elections held before the one forecast (2019 for the 2022 fold; 2019 and 2022 for
  2025; 2019, 2022 and 2025 for the next election), with the national vote set to the actual result.
* personal vote: in seats a sitting independent defends, the Ind/Other vote follows only part of
  the national change; the share is fitted on the federal sitting-independent defences held
  before the forecast.
* count: candidate-level, full preferences, with flows fitted to every exclusion in the AEC
  distributions of preferences of the previous federal election (``count_check.full_count_params``).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ...calibrate import fit_spatial, residuals
from ...flows import affinity_matrix, conditional
from ...score import score
from ...simulate import simulate
from . import cycles as C
from . import local_info as LI
from . import results as R
from . import senate as S

AEC_CACHE = Path("/home/claude/aec-cache")   # Senate distribution zips (model/scripts/fetch_aec_federal.py --senate-dop)
from .count_check import full_count_params

POLL_ERROR_SD = {"ALP": 2.3, "LIB_NAT": 2.7, "ONP": 3.0, "GRN": 2.0, "OTH_IND": 1.5}
SEATS = 150
MAJORITY = 76
TRAIN = {2022: (2019,), 2025: (2019, 2022), 2028: (2019, 2022, 2025)}
FAM = list(C.FAMILIES)


def personal_vote_cases(repo_root, years) -> pd.DataFrame:
    """Sitting Ind/Other members (independents, Katter's, Centre Alliance) defending a seat they won as
    Ind/Other at the previous election. Members who won as Liberal or National and later sat as
    independents (Hughes 2022; Calare, Moore and Monash 2025) are left out: their earlier vote was a
    Coalition vote, so it says nothing about how a personal Ind/Other vote holds up."""
    rows = []
    for y in years:
        cyc = C.load_fold(repo_root, y)
        d = cyc.districts.set_index("district_id")
        prev_nat = C.outcome(repo_root, C.PREVIOUS[y])["statewide"]["OTH_IND"] if C.PREVIOUS[y] in R.YEARS else None
        nat = cyc.outcome["statewide"]["OTH_IND"]
        hist = R.read(repo_root, y, "HouseFirstPrefsByCandidateByVoteTypeDownload")
        sitting = set(hist.loc[hist.HistoricElected.astype(str).eq("Y"), "CandidateID"])
        fp = R.first_prefs(repo_root, y)
        pf = R.first_prefs(repo_root, C.PREVIOUS[y]) if C.PREVIOUS[y] in R.YEARS else fp.iloc[:0]
        pw = pf[pf.elected]
        prev_winner = {(dn, str(sn).upper()): C._fam(g) for dn, sn, g in zip(pw.DivisionNm, pw.Surname, pw.group)}
        for did, g in fp.groupby("DivisionID"):
            s = g[g.CandidateID.isin(sitting)]
            if len(s) != 1 or C._fam(s.group.iloc[0]) != "OTH_IND" or prev_nat is None:
                continue
            won_as = prev_winner.get((g.DivisionNm.iloc[0], str(s.Surname.iloc[0]).upper()))
            if won_as != "OTH_IND":
                continue
            rows.append({"cycle": f"FED{y}", "district": g.DivisionNm.iloc[0], "member": s.Surname.iloc[0],
                         "prior_oth_ind_share": round(float(d.loc[did, "OTH_IND"]), 4),
                         "outcome_oth_ind_share": round(float(cyc.outcome["primaries"].loc[did, "OTH_IND"]), 4),
                         "national_oth_ind_log_change": round(float(np.log(nat / prev_nat)), 4)})
    return pd.DataFrame(rows)


def personal_vote_retention(cases: pd.DataFrame) -> float:
    x = cases.national_oth_ind_log_change.to_numpy(float)
    y = np.log(cases.outcome_oth_ind_share.to_numpy(float) / cases.prior_oth_ind_share.to_numpy(float))
    return float(np.clip((x * y).sum() / (x * x).sum(), 0.0, 1.0))


FAM4 = ("ALP", "LIB_NAT", "GRN", "OTH_IND")


def _without_onp(cyc):
    """The cycle with One Nation folded into Other/Independent. One Nation's House coverage changed from
    cycle to cycle (59 seats in 2019), so a residual where it did not stand would be read as a huge
    One Nation miss and, through the per-division centring, push every other family up."""
    import dataclasses
    d = cyc.districts.copy()
    d["OTH_IND"] = d.OTH_IND + d.ONP
    d = d.drop(columns=["ONP", "onp_local_log"])
    prim = cyc.outcome["primaries"].copy()
    prim["OTH_IND"] = prim.OTH_IND + prim.ONP
    state = dict(cyc.outcome["statewide"]); state["OTH_IND"] += state.pop("ONP")
    out = dict(cyc.outcome, primaries=prim.loc[:, list(FAM4)], statewide=state)
    return dataclasses.replace(cyc, families=FAM4, districts=d, outcome=out)


GRN_GRID = tuple(round(0.5 + 0.05 * i, 2) for i in range(17))   # 0.50 .. 1.30


def fit_grn_local_coef(cycles) -> float:
    """How strongly the Greens' previous local pattern carries into the next result. The VIC engine fixed
    it at 1.28 (Greens strongholds swing harder than their prior share implies). Here it is chosen on the
    training elections only: the value with the smallest pooled spread of Greens residuals."""
    best = None
    for k in GRN_GRID:
        sd = float(pd.concat([residuals(c, {"spatial": {"grn_local_coef": k}}).GRN for c in cycles]).std())
        if best is None or sd < best[1] - 1e-9:
            best = (k, sd)
    return best[0]


def spatial_config(repo_root, years) -> dict:
    """State (region) and division spread and incumbency, fitted on ``years`` with One Nation folded into
    Other/Independent; One Nation then takes the widest of the Labor, Coalition and Greens values (the
    rule the VIC and NSW forecasts use for a party without a stable history)."""
    cycles = [_without_onp(C.load_fold(repo_root, y)) for y in years]
    k = fit_grn_local_coef(cycles)
    frames = [residuals(c, {"spatial": {"grn_local_coef": k}}) for c in cycles]
    fit = fit_spatial(frames, FAM4)
    fit["grn_local_coef"] = k
    for k in ("region_sd", "district_sd"):
        fit[k]["ONP"] = max(fit[k][f] for f in ("ALP", "LIB_NAT", "GRN"))
    return fit


SHARED_CASES = "data/shared/personal_vote/sitting_independents.csv"


def all_personal_vote_cases(repo_root, year: int) -> pd.DataFrame:
    """Federal defences from the training years plus the VIC and NSW state defences held in an earlier
    calendar year (``data/shared/personal_vote``); federal cases alone are too few for the 2022 fold."""
    fed = personal_vote_cases(repo_root, TRAIN[year])
    st = pd.read_csv(Path(repo_root) / SHARED_CASES)
    st = st[st.cycle.str[-4:].astype(int) < year].rename(columns={"statewide_oth_ind_log_change": "national_oth_ind_log_change"})
    st = st.assign(member="")[["cycle", "district", "member", "prior_oth_ind_share", "outcome_oth_ind_share",
                               "national_oth_ind_log_change"]]
    return pd.concat([fed, st], ignore_index=True)


def config(repo_root, year: int) -> dict:
    years = TRAIN[year]
    sp = spatial_config(repo_root, years)
    cases = all_personal_vote_cases(repo_root, year)
    sp["personal_vote"] = {"OTH_IND": round(personal_vote_retention(cases), 4)} if len(cases) else {}
    return {"poll": {"mode": "v2", "half_life": 21, "trend": True, "trend_damping": 0.5,
                     "error_sd": POLL_ERROR_SD, "rho_alp_coalition": -0.5},
            "spatial": sp,
            "count": {"mode": "candidate", "state_noise": 0.25, "district_noise": 0.25},
            "_train_years": list(years), "_personal_vote_cases": cases.to_dict("records")}


def _cfg(cfg: dict) -> dict:
    return {k: v for k, v in cfg.items() if not k.startswith("_")}


def senate_block(repo_root, cyc, res, cfg: dict, L: np.ndarray, year: int, base_year: int, seed: int) -> dict:
    """Senate seats from the House simulation: state House draws -> Senate family shares -> ticket count."""
    rng = np.random.default_rng(seed + 7)
    house_states = S.state_draws(res.state_draws, cyc.districts, FAM, cfg["spatial"]["region_sd"], rng)
    tickets = S.ticket_table(repo_root, year if year in R.YEARS else base_year, base_year)
    ratios = S.senate_house_ratios(repo_root, base_year)
    e = S.exhaustion_rates(repo_root, (base_year,), AEC_CACHE)
    sim = S.simulate_senate(tickets, house_states, ratios, FAM, L, e, rng)
    out = S.summarise(sim, FAM)
    out["exhaustion"] = {k: round(v, 3) for k, v in e.items()}
    return out, sim


def hold_baseline(cyc) -> float:
    """Share of divisions where the family holding the seat going in won it."""
    w = cyc.outcome["winners"]
    d = cyc.districts
    return float(np.mean([w[i] == inc for i, inc in zip(d.district_id, d.incumbent)]))


def backtest(repo_root, year: int, sims: int = 2000, seed: int = 20280501, local: bool = True) -> dict:
    cyc = C.load_fold(repo_root, year)
    cfg = config(repo_root, year)
    local_summary = None
    if local:
        cyc, local_summary = LI.apply(repo_root, cyc, cfg["spatial"])
    flows = full_count_params(repo_root, C.PREVIOUS[year])
    L = affinity_matrix(flows)
    res = simulate(cyc, _cfg(cfg), sims=sims, seed=seed, flow_affinity=L)
    as_was = score(cyc, res)
    actual = np.array([cyc.outcome["statewide"][f] for f in FAM]) / 100
    ores = simulate(cyc, _cfg(cfg), sims=sims, seed=seed, flow_affinity=L, oracle_state=actual)
    oracle_misses = [f"{cyc.districts.set_index('district_id').loc[did, 'district_name']}: {cyc.outcome['winners'][did]} won, "
                     f"forecast {FAM[int(ores.win[k].argmax())]}" for k, did in enumerate(ores.district_ids)
                     if FAM[int(ores.win[k].argmax())] != cyc.outcome["winners"][did]]
    sen, sim = senate_block(repo_root, cyc, res, cfg, L, year, C.PREVIOUS[year], seed)
    el = S.elected_tickets(repo_root, year).set_index(["StateAb", "GroupAb"]).elected
    right, modal_right = [], 0
    senate_states = {}
    for st, x in sim.items():
        t, seats = x["tickets"], x["seats"]
        act = np.array([int(el.get((st, a), 0)) for a in t.GroupAb])
        right.append(np.minimum(seats, act[None, :]).sum(axis=1))
        # most common seat split by ticket vs the actual one
        modal = np.array([np.bincount(seats[:, k]).argmax() for k in range(seats.shape[1])])
        modal_right += int(np.minimum(modal, act).sum())
        senate_states[st] = {"actual": {t.GroupNm.iloc[k]: int(act[k]) for k in np.flatnonzero(act)},
                             "forecast_mean": {t.GroupNm.iloc[k]: round(float(seats[:, k].mean()), 2)
                                               for k in range(len(t)) if seats[:, k].mean() >= 0.1}}
    right = np.sum(right, axis=0)
    senate = {"seats": 40, "expected_seats_right": round(float(right.mean()), 2),
              "most_likely_split_seats_right": modal_right, "elected_by_family": sen["elected"],
              "exhaustion": sen["exhaustion"], "states": senate_states}
    misses = []
    for k, did in enumerate(res.district_ids):
        pred = FAM[int(res.win[k].argmax())]
        act = cyc.outcome["winners"][did]
        if pred != act:
            name = cyc.districts.set_index("district_id").loc[did, "district_name"]
            misses.append(f"{name}: {act} won, forecast {pred} ({res.win[k].max():.2f})")
    return {"year": year, "polling_day": C.POLLING_DAY[year].isoformat(), "polls_used": int(len(cyc.polls)),
            "local_information": local_summary,
            "train_years": cfg["_train_years"], "sims": sims,
            "hold_baseline_winner_accuracy": round(hold_baseline(cyc), 4),
            "as_was": as_was, "national_vote_set_to_actual": score(cyc, ores), "as_was_misses": misses,
            "national_vote_set_to_actual_misses": oracle_misses, "senate": senate,
            "config": _cfg(cfg), "personal_vote_cases": cfg["_personal_vote_cases"]}


def _pct(x, q):
    return float(np.quantile(x, q))


def run(repo_root, cutoff: date, sims: int = 2000, seed: int = 20280501) -> dict:
    cyc = C.load_forecast_cycle(repo_root, cutoff)
    cfg = config(repo_root, 2028)
    cyc, local_summary = LI.apply(repo_root, cyc, cfg["spatial"], cycle=2028)
    flows = full_count_params(repo_root, 2025)
    L = affinity_matrix(flows)
    res = simulate(cyc, _cfg(cfg), sims=sims, seed=seed, flow_affinity=L)
    ch = res.chamber
    alp, coal, onp = (ch[:, FAM.index(f)] for f in ("ALP", "LIB_NAT", "ONP"))
    d = cyc.districts.reset_index(drop=True)
    divisions = []
    for k, did in enumerate(res.district_ids):
        row = d.iloc[k]
        top = sorted(res.pair_counts[k].items(), key=lambda kv: -kv[1][0])[:3]
        pairs = []
        for key, (n, s) in top:
            fs = sorted(key)
            names = [FAM[i] for i in fs] if len(fs) == 2 else [FAM[fs[0]]] * 2
            pairs.append({"pair": names, "probability": round(n / sims, 3), "first_share_pct": round(100 * s / n, 1)})
        divisions.append({"id": int(did), "name": row.district_name, "state": row.region_name, "incumbent": row.incumbent,
                          "win": {f: round(float(res.win[k, j]), 3) for j, f in enumerate(FAM)},
                          "primary_pct": {f: round(100 * float(res.primary[k, j]), 1) for j, f in enumerate(FAM)},
                          "result_2025_pct": {f: round(100 * float(row[f]), 1) for f in FAM},
                          "final_pairs": pairs})
    state = res.state_draws
    sen, _ = senate_block(repo_root, cyc, res, cfg, L, 2028, 2025, seed)
    cont = S.continuing_senators(repo_root, 2025)
    draws = sen.pop("draws")
    chamber = {f: {"mean": round(float(draws[:, j].mean()) + cont.get(f, 0), 1),
                   "p10": float(np.quantile(draws[:, j], .1)) + cont.get(f, 0),
                   "p90": float(np.quantile(draws[:, j], .9)) + cont.get(f, 0)} for j, f in enumerate(FAM)}
    senate = {"seats_up": 40, "chamber": 76, "continuing": cont, "elected": sen["elected"], "chamber_seats": chamber,
              "states": sen["states"], "exhaustion": sen["exhaustion"],
              "ratios_from": 2025, "tickets_from": "2025 tickets, shares within family as in 2025"}
    flows_out = {s: {"alp_vs_onp_to_alp": round(conditional(flows, s, "ALP", "ONP"), 3),
                     "alp_vs_lib_to_alp": round(conditional(flows, s, "ALP", "LIB"), 3)} for s in ("LIB", "NAT", "GRN", "IND", "RMIN", "ONP")}
    return {
        "election": "federal-next", "house": "House of Representatives", "seats": SEATS, "majority": MAJORITY,
        "cutoff": cutoff.isoformat(), "sims": sims, "seed": seed,
        "polls_used": int(len(cyc.polls)), "latest_poll": cyc.polls.date.max().date().isoformat(),
        "national_pct": {f: {"centre": round(100 * float(res.state_centre[j]), 1), "p10": round(100 * _pct(state[:, j], .1), 1),
                             "p90": round(100 * _pct(state[:, j], .9), 1)} for j, f in enumerate(FAM)},
        "seats_by_family": {f: {"mean": round(float(ch[:, j].mean()), 1), "p10": _pct(ch[:, j], .1), "median": _pct(ch[:, j], .5),
                                "p90": _pct(ch[:, j], .9)} for j, f in enumerate(FAM)},
        "seat_histogram": {f: np.bincount(ch[:, j], minlength=SEATS + 1).tolist() for j, f in enumerate(FAM)},
        "seats_held": {f: int((d.incumbent == f).sum()) for f in FAM},
        "probabilities": {
            "alp_majority": round(float((alp >= MAJORITY).mean()), 3),
            "coalition_majority": round(float((coal >= MAJORITY).mean()), 3),
            "onp_majority": round(float((onp >= MAJORITY).mean()), 3),
            "no_majority": round(float(((alp < MAJORITY) & (coal < MAJORITY) & (onp < MAJORITY)).mean()), 3),
            "most_seats": {f: round(float((ch[:, j] > np.max(np.delete(ch, j, 1), axis=1)).mean()), 3) for j, f in enumerate(FAM)},
        },
        "divisions": divisions,
        "senate": senate,
        "local_information": local_summary,
        "flows": {"source": "AEC 2025 distributions of preferences, every exclusion", "implied": flows_out},
        "config": _cfg(cfg), "train_years": cfg["_train_years"], "personal_vote_cases": cfg["_personal_vote_cases"],
        "assumptions": [
            "Boundaries are the 2025 divisions; no redistribution is assumed.",
            "Nominations are not published: the ballot is the 2025 field (major parties, every other candidate with at least 3%), plus One Nation in every division.",
            "One Nation's division pattern is its 2025 Senate vote by division; its House vote at 25% may not spread the same way as at 6%.",
            "The Coalition is one family; Liberal and Nationals candidates stand where they stood in 2025.",
        ],
    }
