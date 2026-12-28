"""New NSW 2027 Legislative Assembly voting-intention polls from Wikipedia, added to the polls file.

    python3 model/scripts/parse_nsw_polls.py --fetch            # download the page, then add new polls
    python3 model/scripts/parse_nsw_polls.py --cache /tmp/wp    # use a page saved earlier
    python3 model/scripts/parse_nsw_polls.py --dry-run          # print what would be added, write nothing

Page (en.wikipedia.org, CC BY-SA 4.0): Opinion_polling_for_the_2027_New_South_Wales_state_election.
Only the "Voting intention" table under "Legislative Assembly" is read; the Legislative Council,
preferred premier, satisfaction, demographic and electorate tables are skipped.

The weekly forecast run calls this before the forecast, so the polls no longer depend on a
separate scheduled job. It only ever ADDS rows: polls already in ``data/nsw/polls/nsw_2027_polls.csv``
are left exactly as they are, notes and hand corrections included. A poll on the page counts as
already in the file when the file has the same pollster (first word, any case) with the same
fieldwork end date, or with the same Labor and Coalition primaries and an end date within 7 days.
Polls in the file but missing from the page are reported and kept.

Columns follow the file: Labor, Coalition, Greens and One Nation primaries; ``oth`` is IND plus
Others (a cell merged across the two is counted once when that brings the total nearer 100);
the two-party-preferred pair is the Labor v Coalition one. Each added row gets a note saying it
came from the weekly refresh, so the review of the pull request knows to check it against the
pollster's own release.
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_federal_polls import MONTHS, _dates, _flat, _num

REPO = Path(__file__).resolve().parents[2]
PAGE = "Opinion_polling_for_the_2027_New_South_Wales_state_election"
SOURCE = f"https://en.wikipedia.org/wiki/{PAGE}"
POLLS = REPO / "data/nsw/polls/nsw_2027_polls.csv"
SKIP_FIRMS = ("ELECTION", "POST-EXIT", "POST-ELECTION", "EXIT POLL")
NOTE = "added by the weekly refresh from Wikipedia; check against the pollster's release"
MATCH_DAYS = 7


def _clean(x) -> str:
    return re.sub(r"\[[^\]]*\]", "", str(x)).strip()


def _month_only(text: str, default_year: int) -> tuple[None, str] | None:
    """'June 2025' or 'Sep–Oct 2024': no start date, and the end is the last day of the last month,
    as the file's own transcriptions record them."""
    t = _clean(text)
    months = [MONTHS[m[:3].lower()] for m in re.findall(r"[A-Za-z]{3,}", t) if m[:3].lower() in MONTHS]
    years = [int(y) for y in re.findall(r"\d{4}", t)]
    if not months or re.search(r"\b\d{1,2}\b", t):
        return None
    y, mo = (years[-1] if years else default_year), months[-1]
    return None, (date(y + mo // 12, mo % 12 + 1, 1) - timedelta(days=1)).isoformat()


def _key(name: str) -> str:
    """Party key of a column such as 'Primary vote | L/NP | Unnamed: 6_level_2'."""
    parts = [p for p in name.split(" | ")[1:] if not p.startswith("Unnamed")]
    return re.sub(r"\[.*?\]|\.", "", parts[0] if parts else "").strip().upper()


def voting_intention_table(html: str) -> pd.DataFrame:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    for t in soup.find_all("table"):
        if "Primary vote" not in t.get_text():
            continue
        heads = [h.get_text(" ", strip=True) for h in t.find_all_previous(["h2", "h3", "h4"], limit=2)]
        if not heads or heads[0] != "Legislative Assembly":   # the h3 under "Voting intention"
            continue
        html_t = re.sub(r'(rowspan|colspan)="(\d+)[^"]*"', r'\1="\2"', str(t))
        df = pd.read_html(io.StringIO(html_t))[0]
        df.columns = [_flat(c) for c in df.columns]
        return df
    raise SystemExit("no Legislative Assembly voting-intention table found on the page")


def parse_page(html: str, default_year: int = 2026) -> pd.DataFrame:
    df = voting_intention_table(html)
    cols = list(df.columns)
    firm_col = next(c for c in cols if c in ("Polling firm", "Brand", "Firm"))
    pv = [c for c in cols if c.startswith("Primary vote")]
    tpp_cols = [c for c in cols if c.lower().startswith("2pp")]
    polls: dict[tuple, dict] = {}
    for _, r in df.iterrows():
        firm = _clean(r[firm_col])
        if not firm or firm == "nan" or any(k in firm.upper() for k in SKIP_FIRMS):
            continue
        dt = _dates(r["Date"], default_year) or _month_only(r["Date"], default_year)
        if dt is None:
            continue
        vals = {_key(c): _num(r[c]) for c in pv}
        alp, lnp, grn, onp = vals.get("ALP"), vals.get("L/NP", vals.get("LNP")), vals.get("GRN"), vals.get("ONP")
        if alp is None or lnp is None:
            continue
        rest = [v for k, v in vals.items() if k not in ("ALP", "L/NP", "LNP", "GRN", "ONP", "UND") and v is not None]
        named = alp + lnp + (grn or 0.0) + (onp or 0.0)
        if len(rest) == 2 and rest[0] == rest[1] and abs(named + rest[0] - 100) < abs(named + sum(rest) - 100):
            rest = rest[:1]
        oth = round(sum(rest), 2) if rest else None
        tpp = {_key(c): _num(r[c]) for c in tpp_cols}
        key = (dt[1], firm, alp, lnp, grn, onp)
        poll = polls.setdefault(key, {
            "fieldwork_start": dt[0], "fieldwork_end": dt[1], "pollster": firm,
            "sample_size": _num(r.get("Sample size")), "mode": None,
            "alp": alp, "lnp": lnp, "grn": grn, "onp": onp, "oth": oth,
            "tpp_alp": None, "tpp_lnp": None, "source_page": SOURCE, "notes": NOTE})
        # Rows repeat once per two-party pairing; keep the Labor v Coalition one.
        if poll["tpp_alp"] is None and tpp.get("ALP") is not None and tpp.get("L/NP") is not None:
            poll["tpp_alp"], poll["tpp_lnp"] = tpp["ALP"], tpp["L/NP"]
    out = pd.DataFrame(list(polls.values()))
    return out.sort_values("fieldwork_end", ascending=False).reset_index(drop=True)


def _first(name) -> str:
    return str(name).split("/")[0].split()[0].lower() if str(name).strip() else ""


def in_file(poll: pd.Series, existing: pd.DataFrame) -> bool:
    end = date.fromisoformat(poll.fieldwork_end)
    for e in existing.itertuples():
        if _first(e.pollster) != _first(poll.pollster) or not isinstance(e.fieldwork_end, str):
            continue
        gap = abs((date.fromisoformat(e.fieldwork_end) - end).days)
        if gap == 0 or (gap <= MATCH_DAYS and e.alp == poll.alp and e.lnp == poll.lnp):
            return True
    return False


def merge(existing: pd.DataFrame, parsed: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(file with new polls on top, the new polls, file polls not found on the page)."""
    new = parsed[[not in_file(p, existing) for _, p in parsed.iterrows()]]
    missing = existing[[isinstance(e.fieldwork_end, str) and not in_file(e, parsed) for _, e in existing.iterrows()]]
    merged = pd.concat([new.reindex(columns=existing.columns), existing], ignore_index=True) if len(new) else existing
    return merged, new, missing


def _cell(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def write_added(path: Path, new: pd.DataFrame, columns: list[str]) -> None:
    """Put the new polls under the header, newest first, and leave every existing line byte for byte."""
    import csv
    with open(path, newline="") as f:
        lines = f.readlines()
    eol = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator=eol)
    for _, r in new.sort_values("fieldwork_end", ascending=False).iterrows():
        w.writerow([_cell(r.get(c)) for c in columns])
    with open(path, "w", newline="") as f:
        f.write(lines[0] + buf.getvalue() + "".join(lines[1:]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("/tmp/nsw-polls-wiki"))
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--polls", type=Path, default=POLLS)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    path = args.cache / f"{PAGE}.html"
    if args.fetch or not path.exists():
        req = urllib.request.Request(SOURCE, headers={"User-Agent": "election-model/1.0"})
        path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    parsed = parse_page(path.read_text())
    existing = pd.read_csv(args.polls, dtype={"fieldwork_start": str, "fieldwork_end": str})
    _, new, missing = merge(existing, parsed)
    print(f"{len(parsed)} polls on the page, {len(existing)} in the file, {len(new)} new")
    for p in new.itertuples():
        print(f"  new: {p.pollster} {p.fieldwork_start} to {p.fieldwork_end}: ALP {p.alp}, L/NP {p.lnp}, "
              f"GRN {p.grn}, ONP {p.onp}, oth {p.oth}, 2PP {p.tpp_alp}-{p.tpp_lnp}")
    for p in missing.itertuples():
        print(f"  in the file but not on the page (kept): {p.pollster} {p.fieldwork_end}")
    if len(new) and not args.dry_run:
        write_added(args.polls, new, list(existing.columns))
        print(f"wrote {args.polls}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
