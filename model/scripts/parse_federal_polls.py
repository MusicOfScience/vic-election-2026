"""National federal voting-intention polls from the Wikipedia polling pages.

    python3 model/scripts/parse_federal_polls.py --fetch            # download the three pages, then parse
    python3 model/scripts/parse_federal_polls.py --cache /tmp/wp    # parse pages saved earlier

Pages (en.wikipedia.org, CC BY-SA 4.0):
  2022 cycle: Opinion_polling_for_the_2022_Australian_federal_election
  2025 cycle: Opinion_polling_for_the_2025_Australian_federal_election
  next cycle: Opinion_polling_for_the_next_Australian_federal_election  (written as 2028, the expected year)

Only the national tables are read: a table with a "Primary vote" header whose nearest
section heading is a year (for example "2026" or "2019–2021"). Seat, state, age-group and
hypothetical-scenario tables are skipped. Election results, post-election surveys and rows
without primary votes are dropped. Where a poll prints separate Liberal and National
figures they are summed. "Others" is everything not Labor, Coalition, Greens or One Nation
(independents, UAP/Trumpet, others); undecided is left out and the rest rescaled to 100.
Rows a table repeats (one per two-party-preferred variant) are kept once.

Also written: state voting intention (``federal_<cycle>_state_polls.csv``, the state tables on
the same pages) and seat polls and MRP seat estimates (``federal_<cycle>_seat_polls.csv``, from
the electorate polling pages), with the same family columns.

After parsing, ``federal_<cycle>_polls_fixes.csv`` and ``federal_<cycle>_polls_added.csv`` (corrections and
additions checked at the pollsters' own releases) are applied; see ``apply_amendments``.

    python3 model/scripts/parse_federal_polls.py --amend-only --cycles 2028   # apply them to the existing files
"""
from __future__ import annotations

import argparse
import io
import re
import urllib.request
from datetime import datetime
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
PAGES = {2022: "Opinion_polling_for_the_2022_Australian_federal_election",
         2025: "Opinion_polling_for_the_2025_Australian_federal_election",
         2028: "Opinion_polling_for_the_next_Australian_federal_election"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
SKIP_FIRMS = ("ELECTION", "POST-EXIT", "POST-ELECTION", "EXIT POLL")


def _num(x) -> float | None:
    if x is None or (isinstance(x, float) and x != x):
        return None
    s = re.sub(r"\[[^\]]*\]", "", str(x)).replace("%", "").replace(",", "").strip()
    m = re.match(r"^-?\d+(\.\d+)?$", s)
    return float(s) if m else None


def _flat(c) -> str:
    parts = list(dict.fromkeys(str(x) for x in (c if isinstance(c, tuple) else (c,))))
    return " | ".join(p for p in parts if not p.startswith("Unnamed"))


def _dates(text: str, default_year: int) -> tuple[str, str] | None:
    """Fieldwork start and end (ISO) from strings like '8–15 Dec', '28 Apr – 2 May 2025', '11–12, 18–19 Dec 2021'."""
    t = re.sub(r"\[[^\]]*\]", "", str(text)).replace("–", "-").replace("—", "-").strip()
    toks = re.findall(r"(\d{1,2})|([A-Za-z]{3,})|(\d{4})", t)
    days, months, years = [], [], []
    for d, m, y in re.findall(r"(\b\d{1,2}\b)|([A-Za-z]{3,})|(\d{4})", t):
        if y:
            years.append(int(y))
        elif d:
            days.append((int(d), len(months)))
        elif m and m[:3].lower() in MONTHS:
            months.append(MONTHS[m[:3].lower()])
    if not days or not months:
        return None
    year = years[-1] if years else default_year
    end_day = days[-1][0]
    end_month = months[-1]
    start_day = days[0][0]
    start_month = months[0] if days[0][1] < len(months) and len(months) > 1 else end_month
    if len(months) > 1 and days[0][1] == 0:
        start_month = months[0]
    start_year = year - 1 if start_month > end_month else year
    try:
        return (datetime(start_year, start_month, start_day).date().isoformat(),
                datetime(year, end_month, end_day).date().isoformat())
    except ValueError:
        return None


def national_tables(html: str):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    for t in soup.find_all("table"):
        if "Primary vote" not in t.get_text():
            continue
        heads = [h.get_text(" ", strip=True) for h in t.find_all_previous(["h2", "h3", "h4"], limit=1)]
        if not heads or not re.fullmatch(r"\d{4}(–\d{4})?", heads[0]):
            continue
        year = int(heads[0][-4:])
        df = pd.read_html(io.StringIO(str(t)))[0]
        df.columns = [_flat(c) for c in df.columns]
        yield year, df


def parse_page(html: str, cycle: int, source: str) -> pd.DataFrame:
    rows = []
    for year, df in national_tables(html):
        cols = list(df.columns)
        pv = [c for c in cols if c.startswith("Primary vote")]
        firm_col = next(c for c in cols if c in ("Polling firm", "Brand", "Firm"))
        for _, r in df.iterrows():
            firm = re.sub(r"\[[^\]]*\]", "", str(r[firm_col])).strip()
            if not firm or firm == "nan" or any(k in firm.upper() for k in SKIP_FIRMS):
                continue
            dt = _dates(r["Date"], year)
            if dt is None:
                continue
            vals = {c.split(" | ", 1)[1] if " | " in c else c: _num(r[c]) for c in pv}
            def get(*keys):
                for k in keys:
                    for name, v in vals.items():
                        if re.sub(r"\[.*?\]|\.", "", name).strip().upper() == k:
                            return v, name
                return None, None
            alp, _ = get("ALP")
            grn, _ = get("GRN")
            onp, _ = get("ONP")
            und, _ = get("UND")
            lib = [v for n, v in vals.items() if re.sub(r"\[.*?\]", "", n).strip() in ("L/NP | Lib", "Lib")]
            nat = [v for n, v in vals.items() if re.sub(r"\[.*?\]", "", n).strip() in ("L/NP | Nat", "Nat")]
            lnp, _ = get("L/NP", "LNP")
            if lnp is None and lib:
                lnp = lib[0] + (nat[0] or 0.0) if nat and nat[0] is not None and nat[0] != lib[0] else lib[0]
            if None in (alp, lnp, grn):
                continue
            known = {"ALP", "GRN", "ONP", "UND", "L/NP", "LNP", "L/NP | LIB", "L/NP | NAT", "LIB", "NAT"}
            others = [v for n, v in vals.items() if v is not None and re.sub(r"\[.*?\]|\.", "", n).strip().upper() not in known]
            other = sum(others)
            total = alp + lnp + grn + (onp or 0.0) + other + (und or 0.0)
            # A cell merged across "Ind" and "Others" is read into both columns: count it once when that
            # brings the printed total back to about 100.
            if len(others) == 2 and others[0] == others[1] and abs(total - others[0] - 100) < abs(total - 100):
                other -= others[0]
                total -= others[0]
            total -= (und or 0.0)
            tpp = {}
            for c in cols:
                if c.lower().startswith("2pp"):
                    k = c.split(" | ")[-1].strip().upper()
                    tpp.setdefault(k, _num(r[c]))
            n = _num(r.get("Sample size"))
            rows.append({"fieldwork_start": dt[0], "fieldwork_end": dt[1], "pollster": firm.split("/")[0].strip(),
                         "sample_size": n, "mode": r.get("Interview mode") if "Interview mode" in cols else None,
                         "alp": alp, "lnp": lnp, "grn": grn, "onp": onp, "oth": round(other, 2), "und": und,
                         "tpp_alp": tpp.get("ALP"), "tpp_lnp": tpp.get("L/NP"),
                         "printed_total": round(total + (und or 0.0), 2), "source_page": source})
    out = pd.DataFrame(rows).drop_duplicates(subset=["fieldwork_end", "pollster", "alp", "lnp", "grn", "onp", "oth"])
    return out.sort_values(["fieldwork_end", "pollster"], ascending=[False, True]).reset_index(drop=True)


def apply_amendments(df: pd.DataFrame, cycle: int, polls_dir: Path) -> pd.DataFrame:
    """Corrections and additions checked against the pollsters' own releases, kept beside the parsed files so the
    weekly re-parse of Wikipedia does not undo them.

    ``federal_<cycle>_polls_fixes.csv``: one field of one parsed poll (matched on pollster, fieldwork end and
    sample size). The fix applies only while the parsed field still holds ``parsed_value``; once Wikipedia is
    corrected it does nothing, and if Wikipedia changes to a third value the row is left alone with a warning.

    ``federal_<cycle>_polls_added.csv``: polls missing from Wikipedia, in the poll-file columns plus ``note``.
    A row is skipped once Wikipedia carries the same poll (same first word of the pollster, fieldwork end and
    sample size), so it is never counted twice."""
    df = df.copy()
    fixes_path = Path(polls_dir) / f"federal_{cycle}_polls_fixes.csv"
    if fixes_path.exists():
        for fx in pd.read_csv(fixes_path, dtype=str).itertuples():
            hit = (df.pollster == fx.pollster) & (df.fieldwork_end.astype(str) == fx.fieldwork_end) & \
                  ((df.sample_size - float(fx.sample_size)).abs() < 0.5)
            if hit.sum() != 1:
                print(f"fix not applied ({hit.sum()} matches): {fx.pollster} {fx.fieldwork_end} {fx.field}")
                continue
            current = str(df.loc[hit, fx.field].iloc[0])
            if current == fx.parsed_value:
                df.loc[hit, fx.field] = fx.value
            elif current != fx.value:
                print(f"fix not applied (parsed {current!r}, expected {fx.parsed_value!r}): {fx.pollster} {fx.fieldwork_end} {fx.field}")
    added_path = Path(polls_dir) / f"federal_{cycle}_polls_added.csv"
    if added_path.exists():
        add = pd.read_csv(added_path).drop(columns=["note"], errors="ignore")
        first = df.pollster.astype(str).str.split().str[0]
        keep = []
        for _, r in add.iterrows():
            dup = (first == str(r.pollster).split()[0]) & (df.fieldwork_end.astype(str) == str(r.fieldwork_end)) & \
                  ((df.sample_size - float(r.sample_size)).abs() < 0.5)
            if not dup.any():
                keep.append(r)
        if keep:
            df = pd.concat([df, pd.DataFrame(keep)[df.columns]], ignore_index=True)
    return df.sort_values(["fieldwork_end", "pollster"], ascending=[False, True]).reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("/tmp/federal-polls-wiki"))
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--out", type=Path, default=REPO / "data/federal/polls")
    ap.add_argument("--cycles", type=int, nargs="+", default=list(PAGES),
                    help="cycles to refresh (the weekly run refreshes only the current term: --cycles 2028)")
    ap.add_argument("--amend-only", action="store_true",
                    help="apply federal_<cycle>_polls_fixes.csv and _polls_added.csv to the existing poll files, without parsing")
    args = ap.parse_args()
    if args.amend_only:
        for cycle in args.cycles:
            path = args.out / f"federal_{cycle}_polls.csv"
            df = apply_amendments(pd.read_csv(path), cycle, args.out)
            df.to_csv(path, index=False)
            print(cycle, len(df), "polls after amendments")
        return
    args.cache.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    for cycle in args.cycles:
        page = PAGES[cycle]
        path = args.cache / f"{page}.html"
        if args.fetch or not path.exists():
            req = urllib.request.Request(f"https://en.wikipedia.org/wiki/{page}", headers={"User-Agent": "election-model/1.0"})
            path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        df = apply_amendments(parse_page(path.read_text(), cycle, f"https://en.wikipedia.org/wiki/{page}"),
                              cycle, args.out)
        df.to_csv(args.out / f"federal_{cycle}_polls.csv", index=False)
        print(cycle, len(df), "polls,", df.fieldwork_end.min(), "to", df.fieldwork_end.max())
    main_sub(args.cache, args.out, args.fetch, args.cycles)


# --------------------------------------------------------------------- state and seat polls
STATE_NAMES = {"New South Wales": "NSW", "Victoria": "VIC", "Queensland": "QLD", "Western Australia": "WA",
               "South Australia": "SA", "Tasmania": "TAS", "Australian Capital Territory": "ACT", "Northern Territory": "NT"}
COALITION = {"LIB", "NAT", "L/NP", "LNP", "CLP", "LP", "NP"}
ELECTORATE_PAGES = {2022: "Electorate_opinion_polling_for_the_2022_Australian_federal_election",
                    2025: "Electorate_opinion_polling_and_projections_for_the_2025_Australian_federal_election",
                    2028: "Electorate_opinion_polling_and_projections_for_the_next_Australian_federal_election"}


def _family_of_column(name: str) -> str:
    n = re.sub(r"\[.*?\]|\.\d+$|\.", "", name).strip().upper()
    n = n.split(" | ")[-1].strip()
    if n == "ALP":
        return "alp"
    if n in COALITION or n in {"L/NP | LIB", "L/NP | NAT"}:
        return "lnp"
    if n == "GRN":
        return "grn"
    if n in {"ON", "ONP", "PHON"}:
        return "onp"
    if n in {"UND", "UNDECIDED"}:
        return "und"
    raw = re.sub(r"\[.*?\]|\.\d+$", "", name).split(" | ")[-1].strip()
    if n in {"IND", "INDEPENDENT"} or (raw and not raw.isupper()):   # "IND", or a candidate's name such as "Pocock"
        return "ind"
    return "oth"


def _primaries(row, cols) -> dict | None:
    """Family primaries from one row, or None when the poll printed no full set (Labor and Coalition needed,
    printed total within 4 of 100). Repeated values from a cell merged across two columns of one family are
    counted once when that brings the total closer to 100."""
    by = {"alp": [], "lnp": [], "grn": [], "onp": [], "ind": [], "oth": [], "und": []}
    for c in cols:
        v = _num(row[c])
        if v is not None:
            by[_family_of_column(c.split(" | ", 1)[1] if " | " in c else c)].append(v)
    if not by["alp"] or not by["lnp"]:
        return None
    out = {}
    for f, vals in by.items():
        tot = sum(vals)
        if len(vals) == 2 and vals[0] == vals[1]:
            alt = tot - vals[0]
            rest = sum(sum(v) for k, v in by.items() if k not in (f, "und"))
            if abs(rest + alt - 100) < abs(rest + tot - 100):
                tot = alt
        out[f] = tot if vals else None
    total = sum(v for k, v in out.items() if k != "und" and v is not None)
    if abs(total - 100) > 4:
        return None
    out["printed_total"] = round(total, 2)
    return out


def _read_table(t) -> pd.DataFrame:
    """read_html on one table, after repairing span attributes written like rowspan="2;"."""
    html = re.sub(r'(rowspan|colspan)="(\d+)[^"]*"', r'\1="\2"', str(t))
    df = pd.read_html(io.StringIO(html))[0]
    df.columns = [_flat(c) for c in df.columns]
    return df


def _heading_match(t, names, limit=2):
    for h in t.find_all_previous(["h2", "h3", "h4"], limit=limit):
        txt = h.get_text(" ", strip=True)
        if txt in names:
            return txt
    return None


def parse_state_polls(html: str, source: str, default_year: int) -> pd.DataFrame:
    """State voting-intention tables (a "Primary vote" table under a state heading, on the national polling page)."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for t in soup.find_all("table"):
        if "Primary vote" not in t.get_text():
            continue
        st = _heading_match(t, STATE_NAMES)
        if st is None:
            continue
        df = _read_table(t)
        if "Seat" in df.columns or "Margin of error" in df.columns:   # seat and Senate tables, not state voting intention
            continue
        firm_col = next((c for c in df.columns if c in ("Polling firm", "Brand", "Firm")), None)
        pv = [c for c in df.columns if c.startswith("Primary vote")]
        for _, r in df.iterrows():
            firm = re.sub(r"\[[^\]]*\]", "", str(r[firm_col])).strip()
            if not firm or firm == "nan" or any(k in firm.upper() for k in SKIP_FIRMS):
                continue
            dt = _dates(r["Date"], default_year)
            p = _primaries(r, pv)
            if dt is None or p is None:
                continue
            rows.append({"state": STATE_NAMES[st], "fieldwork_start": dt[0], "fieldwork_end": dt[1], "pollster": firm,
                         "sample_size": _num(r.get("Sample size")), **p, "source_page": source})
    out = pd.DataFrame(rows)
    if len(out):
        out = out.drop_duplicates(subset=["state", "fieldwork_end", "pollster", "alp", "lnp"]).sort_values(
            ["state", "fieldwork_end"], ascending=[True, False])
    return out.reset_index(drop=True)


def parse_seat_polls(html: str, source: str, default_year: int, divisions: set[str]) -> pd.DataFrame:
    """Seat polls and MRP seat estimates: per-state tables with a Seat column (2022 page) or one table per
    division under the division's heading (2025 and next-election pages). Election-result rows are dropped."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for t in soup.find_all("table"):
        if "Primary vote" not in t.get_text():
            continue
        df = _read_table(t)
        heading = _heading_match(t, divisions, limit=1)
        if "Seat" not in df.columns and heading is None:
            continue
        firm_col = next((c for c in df.columns if c in ("Polling firm", "Brand", "Firm")), None)
        if firm_col is None:
            continue
        pv = [c for c in df.columns if c.startswith("Primary vote")]
        for _, r in df.iterrows():
            firm = re.sub(r"\[[^\]]*\]", "", str(r[firm_col])).strip()
            if not firm or firm == "nan" or "ELECTION" in firm.upper():
                continue
            div = re.sub(r"\[[^\]]*\]", "", str(r["Seat"])).strip() if "Seat" in df.columns else heading
            if div not in divisions:
                continue
            dt = _dates(r["Date"], default_year)
            p = _primaries(r, pv)
            if dt is None or p is None:
                continue
            rows.append({"division": div, "fieldwork_start": dt[0], "fieldwork_end": dt[1], "pollster": firm,
                         "mrp": "MRP" in firm.upper() or "MRP" in str(r.get("Sample size", "")).upper(),
                         "sample_size": _num(r.get("Sample size")), **p, "source_page": source})
    out = pd.DataFrame(rows)
    if len(out):
        out = out.drop_duplicates(subset=["division", "fieldwork_end", "pollster", "alp", "lnp"]).sort_values(
            ["division", "fieldwork_end"], ascending=[True, False])
    return out.reset_index(drop=True)


def divisions_for(cycle: int) -> set[str]:
    year = {2022: 2022, 2025: 2025, 2028: 2025}[cycle]
    d = pd.read_csv(REPO / f"data/federal/aec/{year}/HouseMembersElectedDownload.csv", skiprows=1)
    return set(d.DivisionNm)


def main_sub(cache: Path, out: Path, fetch: bool, cycles=None) -> None:
    for cycle in cycles or list(PAGES):
        page = PAGES[cycle]
        html = (cache / f"{page}.html").read_text()
        sp = parse_state_polls(html, f"https://en.wikipedia.org/wiki/{page}", cycle)
        if sp.empty:
            sp = pd.DataFrame(columns=["state", "fieldwork_start", "fieldwork_end", "pollster", "sample_size", "alp", "lnp",
                                       "grn", "onp", "ind", "oth", "und", "printed_total", "source_page"])
        sp.to_csv(out / f"federal_{cycle}_state_polls.csv", index=False)
        epage = ELECTORATE_PAGES[cycle]
        path = cache / f"{epage}.html"
        if fetch or not path.exists():
            req = urllib.request.Request(f"https://en.wikipedia.org/wiki/{epage}", headers={"User-Agent": "election-model/1.0"})
            path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        seat = parse_seat_polls(path.read_text(), f"https://en.wikipedia.org/wiki/{epage}", cycle, divisions_for(cycle))
        seat.to_csv(out / f"federal_{cycle}_seat_polls.csv", index=False)
        print(cycle, len(sp), "state polls,", len(seat), "seat polls in", seat.division.nunique() if len(seat) else 0, "divisions")


if __name__ == "__main__":
    main()
