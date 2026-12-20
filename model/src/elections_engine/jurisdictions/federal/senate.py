"""Federal Senate: half-Senate count per state and territory, at ballot-group (ticket) level.

The count is the NSW Legislative Council group count (``jurisdictions.nsw.council.count``) run
once per state with 6 seats (quota formal/7 + 1) and once per territory with 2 (formal/3 + 1). Most
Senate ballots are above the line, so a ticket's surplus stays with its next candidate. When a ticket
is excluded, a share ``e`` of its ballots exhausts (optional preferences between tickets since 2016)
and the rest goes to continuing tickets with the House flow model (engine groups).

Exhaustion ``e`` is the pooled share of ballots leaving a ticket that exhausted, over every count of
the AEC Senate distributions of preferences of the training elections (``exhaustion_rate``).

Checks (``count_check``): feeding each election's actual ticket votes into the count with ``e`` and
flows from the previous election must elect the real senators, ticket by ticket.
"""
from __future__ import annotations

import io
import json
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from ...flows import affinity_matrix
from ...groups import FAMILY_OF, GROUPS
from ..nsw.council import count as group_count
from . import results as R

REPO = Path(__file__).resolve().parents[5]
SEATS = R.SENATE_SEATS
EVENTS = {2016: 20499, 2019: 24310, 2022: 27966, 2025: 31496}
COALITION_TICKET = {"LP", "NP", "LNP", "LNQ", "CLP", "LIB", "NAT"}
# Senators not up at the next half-Senate election (elected in 2025 for six years), by family.
GI = {g: i for i, g in enumerate(GROUPS)}


def _fam(g: str) -> str:
    return FAMILY_OF.get(g, "OTH_IND") if FAMILY_OF.get(g) in ("ALP", "LIB_NAT", "ONP", "GRN") else "OTH_IND"


def ticket_votes(repo_root, year: int) -> pd.DataFrame:
    """Per state and ticket: votes, engine group and family (ungrouped candidates dropped)."""
    s = R.read(repo_root, year, "SenateFirstPrefsByStateByGroupByVoteTypeDownload")
    s = s[~s.GroupNm.astype(str).str.upper().str.contains("UNGROUPED")].copy()
    s["votes"] = s.TotalVotes.astype(float)
    s["group"] = [R.party_group(a if a in ("ALP", "LP", "NP", "LNP", "CLP", "GRN", "ON") else None, n)
                  for a, n in zip(s.GroupAb, s.GroupNm)]
    s["family"] = s.group.map(_fam)
    return s[["StateAb", "GroupAb", "GroupNm", "group", "family", "votes"]].reset_index(drop=True)


def elected_tickets(repo_root, year: int) -> pd.DataFrame:
    """Per state and ticket: senators elected. A Liberal or National elected from a joint Coalition ticket
    is credited to that ticket."""
    e = R.read(repo_root, year, "SenateSenatorsElectedDownload")
    tv = ticket_votes(repo_root, year)
    rows = []
    for st, g in e.groupby("StateAb"):
        tickets = tv[tv.StateAb == st]
        abbs = set(tickets.GroupAb)
        coal = tickets[tickets.family == "LIB_NAT"].sort_values("votes", ascending=False)
        for r in g.itertuples():
            ab = r.PartyAb
            if ab not in abbs and ab in COALITION_TICKET and len(coal):
                ab = coal.GroupAb.iloc[0]
            if ab not in abbs:
                name_hit = tickets[tickets.GroupNm.astype(str).str.upper() == str(r.PartyNm).upper()]
                if len(name_hit):
                    ab = name_hit.GroupAb.iloc[0]
                else:   # e.g. Labor elected from the "Labor/Country Labor" ticket (NSW 2019)
                    grp = R.party_group(r.PartyAb, r.PartyNm)
                    same = tickets[tickets.group == grp].sort_values("votes", ascending=False)
                    ab = same.GroupAb.iloc[0] if len(same) else ab
            rows.append({"StateAb": st, "GroupAb": ab})
    return pd.DataFrame(rows).groupby(["StateAb", "GroupAb"]).size().rename("elected").reset_index()


@lru_cache(maxsize=None)
def _dop(year: int, state: str, cache: str) -> pd.DataFrame:
    z = Path(cache) / str(EVENTS[year]) / "SenateDop.zip"
    with zipfile.ZipFile(z) as f:
        name = next(n for n in f.namelist() if n.endswith(f"-{state}.csv"))
        return pd.read_csv(io.BytesIO(f.read(name)))


def exhaustion_from_dop(year: int, cache: Path) -> dict:
    """Per state: ballots exhausted / ballots leaving their ticket, summed over every count."""
    out = {}
    for st in R.STATES:
        d = _dop(year, st, str(cache))
        d["Ticket"] = d.Ticket.astype(str).str.strip()
        d["v"] = pd.to_numeric(d.VoteTransferred, errors="coerce").fillna(0.0)
        ex = left = 0.0
        for _, c in d[d.Count > 1].groupby("Count"):
            exh = c.loc[c.Surname == "Exhausted", "v"].sum()
            tk = c[(c.Surname != "Exhausted") & (c.Surname != "Gain/Loss")].groupby("Ticket").v.sum()
            out_of_tickets = -tk[tk < 0].sum()
            if out_of_tickets > 0:
                ex += max(exh, 0.0); left += out_of_tickets
        out[st] = ex / left if left else 0.0
    return out


def exhaustion_rates(repo_root, years, cache: Path) -> dict:
    """Pooled over ``years`` per state, written to data/federal/senate/exhaustion.json for reuse."""
    path = Path(repo_root) / "data/federal/senate/exhaustion.json"
    stored = json.loads(path.read_text()) if path.exists() else {}
    for y in years:
        if str(y) not in stored:
            stored[str(y)] = exhaustion_from_dop(y, cache)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stored, indent=1, sort_keys=True) + "\n")
    return {st: float(np.mean([stored[str(y)][st] for y in years])) for st in R.STATES}


def count_state(tv: pd.DataFrame, L: np.ndarray, e: float, seats: int) -> np.ndarray:
    return group_count(tv.votes.to_numpy(float), np.array([GI[g] for g in tv.group]), L, e, seats=seats)


def count_check(repo_root=REPO, cache: Path = Path("/home/claude/aec-cache")) -> dict:
    """Actual ticket votes, previous election's House full-count flows and Senate exhaustion: seats right."""
    from .count_check import full_count_params
    out = {}
    for year, prev in ((2019, 2016), (2022, 2019), (2025, 2022)):
        L = affinity_matrix(full_count_params(repo_root, prev))
        e = exhaustion_rates(repo_root, (prev,), cache)
        tv = ticket_votes(repo_root, year)
        el = elected_tickets(repo_root, year).set_index(["StateAb", "GroupAb"]).elected
        right, total, wrong = 0, 0, []
        for st in R.STATES:
            t = tv[tv.StateAb == st].reset_index(drop=True)
            won = count_state(t, L, e[st], SEATS[st])
            act = np.array([int(el.get((st, a), 0)) for a in t.GroupAb])
            right += int(np.minimum(won, act).sum()); total += SEATS[st]
            for k in np.flatnonzero(won != act):
                wrong.append(f"{st} {t.GroupNm.iloc[k]}: model {int(won[k])}, actual {int(act[k])}")
        out[str(year)] = {"flows_and_exhaustion_from": prev, "seats_right": right, "seats": total,
                          "exhaustion": {k: round(v, 3) for k, v in e.items()}, "differences": wrong}
    return out


# ----------------------------------------------------------------------------- forecast
def senate_house_ratios(repo_root, year: int) -> pd.DataFrame:
    """Senate family share / House family share, per state, at ``year``."""
    tv = ticket_votes(repo_root, year)
    sen = tv.groupby(["StateAb", "family"]).votes.sum().unstack(fill_value=0.0)
    sen = sen.div(sen.sum(axis=1), axis=0)
    fp = R.first_prefs(repo_root, year)
    fp["family"] = fp.group.map(_fam)
    house = fp.groupby(["StateAb", "family"]).votes.sum().unstack(fill_value=0.0)
    house = house.div(house.sum(axis=1), axis=0)
    fams = ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"]
    r = (sen.reindex(columns=fams, fill_value=0.0) / house.reindex(columns=fams, fill_value=0.0).replace(0, np.nan))
    return r.fillna(1.0).clip(0.3, 3.0)


def state_draws(national: np.ndarray, districts: pd.DataFrame, fams: list, region_sd: dict,
                rng: np.random.Generator) -> dict:
    """House family shares per state and draw: the national draw times the state's previous deviation and its
    local-information shift (``lp_adj``), with a random state shock of the fitted state spread."""
    d = districts
    w = d.enrolled_electors.to_numpy(float)
    base = d[fams].to_numpy(float)
    nat_prior = np.average(base, axis=0, weights=w)
    adj = np.column_stack([d[f"lp_adj_{f}"].to_numpy(float) if f"lp_adj_{f}" in d else np.zeros(len(d)) for f in fams])
    sd = np.array([float(region_sd.get(f, 0.1)) for f in fams])
    out = {}
    for st in sorted(d.region_name.unique()):
        m = (d.region_name == st).to_numpy()
        prior = np.average(base[m], axis=0, weights=w[m])
        shift = np.average(adj[m], axis=0, weights=w[m])
        lg = np.log(np.clip(national, 1e-6, None)) + np.log(np.clip(prior, 1e-4, None) / np.clip(nat_prior, 1e-4, None)) + shift
        lg = lg + rng.normal(0, 1, national.shape) * sd
        p = np.exp(lg - lg.max(axis=1, keepdims=True))
        out[st] = p / p.sum(axis=1, keepdims=True)
    return out


def ticket_table(repo_root, year: int, base_year: int) -> pd.DataFrame:
    """Tickets standing at ``year`` with their share within family from ``base_year`` (same ticket
    abbreviation in the same state). A ticket new to its state starts small: 5% of its family (a separate
    Nationals ticket beside a Liberal one, say), or for Ind/Other half the smallest existing share. A family
    with no ticket from ``base_year`` shares equally."""
    tv = ticket_votes(repo_root, year)
    bv = ticket_votes(repo_root, base_year)
    bv["within"] = bv.votes / bv.groupby(["StateAb", "family"]).votes.transform("sum")
    prev = bv.set_index(["StateAb", "GroupAb"]).within
    tv["within"] = [prev.get((s, a), np.nan) for s, a in zip(tv.StateAb, tv.GroupAb)]
    def floor(x):
        if not x.notna().any():
            return pd.Series(1.0, index=x.index)
        small = x.min() / 2 if x.name[1] == "OTH_IND" else 0.05
        return x.fillna(small)
    tv["within"] = tv.groupby(["StateAb", "family"], group_keys=False).within.apply(floor)
    tv["within"] = tv.within / tv.groupby(["StateAb", "family"]).within.transform("sum")
    return tv


def simulate_senate(tickets: pd.DataFrame, house_states: dict, ratios: pd.DataFrame, fams: list, L: np.ndarray,
                    exhaustion: dict, rng: np.random.Generator, concentration: float = 60.0) -> dict:
    """Seats per ticket per draw, by state. Senate family share = House state share x Senate/House ratio,
    renormalised; Ind/Other is split among its tickets with Dirichlet noise around their shares."""
    out = {}
    for st, H in house_states.items():
        t = tickets[tickets.StateAb == st].reset_index(drop=True)
        r = ratios.reindex(index=[st], columns=fams).fillna(1.0).to_numpy()[0]
        S = H * r[None, :]
        S = S / S.sum(axis=1, keepdims=True)
        fi = np.array([fams.index(f) for f in t.family])
        seats = np.zeros((len(S), len(t)), int)
        for k in range(len(S)):
            v = np.zeros(len(t))
            for j in set(fi):
                m = fi == j
                wv = t.within.to_numpy(float)[m]
                if m.sum() > 1 and fams[j] == "OTH_IND":
                    wv = rng.dirichlet(np.maximum(wv * concentration, 0.05))
                v[m] = S[k, j] * wv
            seats[k] = count_state(t.assign(votes=v * 1e6), L, exhaustion[st], SEATS[st])
        out[st] = {"tickets": t, "seats": seats}
    return out


def continuing_senators(repo_root, year: int = 2025) -> dict:
    """Senators elected for six years at ``year`` (state senators), by family: they sit through the next election."""
    e = R.read(repo_root, year, "SenateSenatorsElectedDownload")
    e = e[~e.StateAb.isin(["ACT", "NT"])]
    fam = [_fam(R.party_group(a, n)) for a, n in zip(e.PartyAb, e.PartyNm)]
    return pd.Series(fam).value_counts().to_dict()


def summarise(sim: dict, fams: list) -> dict:
    """Seats by family (mean and 80% range) and the tickets most likely to win a seat, per state and nationally."""
    draws = len(next(iter(sim.values()))["seats"])
    nat = np.zeros((draws, len(fams)), int)
    states = {}
    for st, x in sim.items():
        t, s = x["tickets"], x["seats"]
        fi = np.array([fams.index(f) for f in t.family])
        fam_seats = np.zeros((draws, len(fams)), int)
        for j in range(len(fams)):
            fam_seats[:, j] = s[:, fi == j].sum(axis=1)
        nat += fam_seats
        tk = [{"ticket": t.GroupNm.iloc[k], "family": t.family.iloc[k], "seats_mean": round(float(s[:, k].mean()), 2),
               "p_at_least_one": round(float((s[:, k] >= 1).mean()), 3)} for k in range(len(t)) if s[:, k].mean() >= 0.02]
        states[st] = {"seats": SEATS[st], "families": {f: round(float(fam_seats[:, j].mean()), 2) for j, f in enumerate(fams)},
                      "tickets": sorted(tk, key=lambda r: -r["seats_mean"])}
    return {"elected": {f: {"mean": round(float(nat[:, j].mean()), 1), "p10": float(np.quantile(nat[:, j], .1)),
                            "p90": float(np.quantile(nat[:, j], .9))} for j, f in enumerate(fams)},
            "states": states, "draws": nat}
