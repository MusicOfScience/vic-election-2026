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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("/tmp/federal-polls-wiki"))
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--out", type=Path, default=REPO / "data/federal/polls")
    args = ap.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    for cycle, page in PAGES.items():
        path = args.cache / f"{page}.html"
        if args.fetch or not path.exists():
            req = urllib.request.Request(f"https://en.wikipedia.org/wiki/{page}", headers={"User-Agent": "election-model/1.0"})
            path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        df = parse_page(path.read_text(), cycle, f"https://en.wikipedia.org/wiki/{page}")
        df.to_csv(args.out / f"federal_{cycle}_polls.csv", index=False)
        print(cycle, len(df), "polls,", df.fieldwork_end.min(), "to", df.fieldwork_end.max())


if __name__ == "__main__":
    main()
