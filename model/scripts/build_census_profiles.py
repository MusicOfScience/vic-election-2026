"""Build 2021 Census profiles for state Legislative Assembly districts: NSW (93 districts, 2023
boundaries) or VIC (88 districts, the 2021 redistribution used in 2022 and 2026).

ABS publishes Census tables for state electoral divisions only on the 2021 ASGS boundaries,
which in NSW are the pre-2021-redistribution districts. The 2023 districts are built here
from SA1 tables instead:

1. Every 2021 mesh block (MB) is assigned to a 2023 district by the ABS SED allocation file
   (SED_2025_AUST; for NSW it is identical to SED_2022 and SED_2024, which this script checks).
2. Each SA1 is split across districts in proportion to its MBs' Census counts: persons usually
   resident for person tables, private dwellings for dwelling and household tables. An SA1
   with no counted persons (or dwellings) falls back to the other count, then to land area.
3. Every SA1 cell from the General Community Profile (GCP) DataPack is multiplied by those
   weights and summed into districts.

Inputs (all ABS, CC BY 4.0) are downloaded into --cache if missing and checked by SHA-256
when a manifest already exists. Outputs go to data/nsw/census/2021/.

Usage: python model/scripts/build_census_profiles.py --state nsw --cache /path/to/abs-cache
       python model/scripts/build_census_profiles.py --state vic --cache /path/to/abs-cache
Needs openpyxl (pip install openpyxl) to read the ABS workbooks.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import shutil
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATES = {
    "nsw": {"code": "1", "abbr": "NSW", "out": REPO / "data" / "nsw" / "census" / "2021", "districts": 93,
            "election": "2023", "boundaries": "NSW Legislative Assembly districts, 2021 redistribution (used at the 2023 election)",
            "names": "NSWEC 2023"},
    "vic": {"code": "2", "abbr": "VIC", "out": REPO / "data" / "vic" / "census" / "2021", "districts": 88,
            "election": "2026", "boundaries": "VIC Legislative Assembly districts, 2021 redistribution (used at the 2022 and 2026 elections)",
            "names": "VEC 2026"},
}
S = STATES["nsw"]
OUT = S["out"]
TURNOUT_2023 = REPO / "data" / "nsw" / "history" / "2023" / "la_turnout.csv"
VIC_RESULTS_2026 = REPO / "model" / "data" / "validation" / "postelection-2026" / "vec_2026_assembly_results.csv"
VIC_ENROLMENT_2026 = REPO / "model" / "data" / "processed" / "vec_enrolment_district_2026-09-04.csv"

ASGS = ("https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/"
        "edition-3-july-2021-june-2026/access-and-downloads/allocation-files/")
DATAPACK = "https://www.abs.gov.au/census/find-census-data/datapacks/download/"
SOURCES = {
    "sed_2025": (ASGS + "SED_2025_AUST.xlsx", "SED_2025_AUST.xlsx",
                 "ASGS Edition 3 non-ABS structures: MB 2021 to SED 2025 allocation file"),
    "sed_2024": (ASGS + "SED_2024_AUST.xlsx", "SED_2024_AUST.xlsx", "MB 2021 to SED 2024 allocation file (check only)"),
    "sed_2022": (ASGS + "SED_2022_AUST.xlsx", "SED_2022_AUST.xlsx", "MB 2021 to SED 2022 allocation file (check only)"),
    "mb_2021": (ASGS + "MB_2021_AUST.xlsx", "MB_2021_AUST.xlsx", "ASGS Edition 3 main structure: MB 2021 to SA1 2021"),
    "mb_counts": ("https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/2021/"
                  "Mesh%20Block%20Counts%2C%202021.xlsx", "Mesh_Block_Counts_2021.xlsx",
                  "2021 Census mesh block counts (persons usually resident, dwellings), released 28 June 2022"),
}


def state_sources(abbr: str) -> dict:
    return {
        "gcp_sa1": (DATAPACK + f"2021_GCP_SA1_for_{abbr}_short-header.zip", f"2021_GCP_SA1_for_{abbr}_short-header.zip",
                    f"2021 Census General Community Profile DataPack, SA1 for {abbr} (release 2, Jan 2023 build)"),
        "gcp_ste": (DATAPACK + f"2021_GCP_STE_for_{abbr}_short-header.zip", f"2021_GCP_STE_for_{abbr}_short-header.zip",
                    f"2021 Census General Community Profile DataPack, state total for {abbr}"),
    }


SOURCES.update(state_sources("NSW"))
NON_DISTRICT = {"Migratory - Offshore - Shipping (NSW)", "No usual address (NSW)"}

# GCP tables that count dwellings or households; everything else counts persons.
DWELLING_TABLES = {"G33", "G35", "G36", "G37"}
TABLES = ["G01", "G04A", "G04B", "G09F", "G09G", "G09H", "G13C", "G13D", "G13E", "G14",
          "G17B", "G17C", "G29", "G33", "G35", "G36", "G37", "G43", "G60B"]

# --- the variables written to district_counts.csv -------------------------------------------
COUNT_COLUMNS = {
    # persons and age
    "persons": "Tot_P_P",
    "indigenous": "Indigenous_P_Tot_P",
    "born_australia": "Birthplace_Australia_P", "born_overseas": "Birthplace_Elsewhere_P",
    "born_china": "P_China_Tot", "born_india": "P_India_Tot", "born_england": "P_England_Tot",
    "born_new_zealand": "P_New_Zealand_Tot", "born_vietnam": "P_Vietnam_Tot",
    "born_philippines": "P_Philippines_Tot", "born_lebanon": "P_Lebanon_Tot", "born_iraq": "P_Iraq_Tot",
    "born_nepal": "P_Nepal_Tot",
    "citizens": "Australian_citizen_P",
    # language used at home
    "lang_english_only": "Lang_used_home_Eng_only_P", "lang_other": "Lang_used_home_Oth_Lang_P",
    "lang_mandarin": "POL_CL_Mandarin_Tot", "lang_cantonese": "POL_CL_Canton_Tot", "lang_arabic": "POL_Arabic_Tot",
    "lang_vietnamese": "POL_Vietnamese_Tot", "lang_hindi": "POL_IAL_Hindi_Tot", "lang_punjabi": "POL_IAL_Punjabi_Tot",
    "lang_nepali": "POL_IAL_Nepali_Tot", "lang_greek": "POL_Greek_Tot", "lang_italian": "POL_Italian_Tot",
    "lang_korean": "POL_Korean_Tot", "lang_filipino_tagalog": ("POL_SAL_Filipin_Tot", "POL_SAL_Tagalog_Tot"),
    # religion
    "rel_total": "Tot_P@G14", "rel_not_stated": "Religious_affiliation_ns_P",
    "rel_christian": "Christianity_Tot_P", "rel_catholic": "Christianity_Catholic_P",
    "rel_anglican": "Christianity_Anglican_P",
    "rel_orthodox": ("Christianity_Eastrn_Orthdox_P", "Christianity_Orintal_Orthdx_P"),
    "rel_pentecostal": "Christianity_Pentecostal_P", "rel_islam": "Islam_P", "rel_hinduism": "Hinduism_P",
    "rel_buddhism": "Buddhism_P", "rel_judaism": "Judaism_P", "rel_sikhism": "Othr_Rel_Sikhism_P",
    "rel_none_secular": "SB_OSB_NRA_Tot_P",
    # school and qualifications (persons 15+)
    "school_yr12": "High_yr_schl_comp_Yr_12_eq_P",
    "school_left_stated": ("High_yr_schl_comp_Yr_12_eq_P", "High_yr_schl_comp_Yr_11_eq_P",
                           "High_yr_schl_comp_Yr_10_eq_P", "High_yr_schl_comp_Yr_9_eq_P",
                           "High_yr_schl_comp_Yr_8_belw_P", "High_yr_schl_comp_D_n_g_sch_P"),
    "persons_15_plus": "P_15_yrs_over_P",
    "qual_postgrad": "non_sch_qual_PostGrad_Dgre_P", "qual_graddip": "non_sch_qual_Gr_Dip_Gr_Crt_P",
    "qual_bachelor": "non_sch_qual_Bchelr_Degree_P", "qual_adv_diploma": "non_sch_qual_Advnd_Dip_Dip_P",
    "qual_cert_3_4": "non_sch_qual_Cert3a4_Level_P",
    # labour force (persons 15+)
    "lf_employed_full_time": "lfs_Emplyed_wrked_full_time_P", "lf_employed_part_time": "lfs_Emplyed_wrked_part_time_P",
    "lf_unemployed": "lfs_Unmplyed_lookng_for_wrk_P", "lf_labour_force": "lfs_Tot_LF_P",
    "lf_not_in_labour_force": "lfs_N_the_labour_force_P",
    # occupation (employed persons)
    "occ_managers": "P_Tot_Managers", "occ_professionals": "P_Tot_Professionals",
    "occ_technicians_trades": "P_Tot_TechnicTrades_W", "occ_community_personal": "P_Tot_CommunPersnlSvc_W",
    "occ_clerical_admin": "P_Tot_ClericalAdminis_W", "occ_sales": "P_Tot_Sales_W",
    "occ_machinery_drivers": "P_Tot_Mach_oper_drivers", "occ_labourers": "P_Tot_Labourers",
    "occ_not_stated": "P_Tot_Occu_ID_NS", "occ_total": "P_Tot_Tot@G60",
    # moved address
    "moved_5yr_same": "Migtn_Lvd_sme_add_5_yrs_ago_P", "moved_5yr_different": "Mign_Lvd_Diff_add_5_yrs_ago_P",
    # families
    "families_total": "Total_P@G29", "families_one_parent": "OPF_Total_P",
    "families_couple_children_u15": "CF_ChU15_a_Total_P",
    # dwellings and households (dwelling-weighted)
    "opd_dwellings": "OPDs_Tot_OPDs_Dwellings", "opd_persons": "OPDs_Tot_OPDs_Persons",
    "opd_flat_apartment": "OPDs_Flt_apart_Tot_Dwgs",
    "hh_total": "Total_Total@G35", "hh_lone_person": "Num_Psns_UR_1_Total",
    "ten_owned_outright": "O_OR_Total", "ten_mortgage": "O_MTG_Total", "ten_rented": "R_Tot_Total",
    "ten_social_housing": ("R_ST_h_auth_Total", "R_Com_Hp_Total"),
    "ten_total": "Total_Total@G37", "ten_not_stated": "Ten_type_NS_Total",
    "hhinc_not_fully_stated": ("Partial_income_stated_Tot", "All_incomes_not_stated_Tot"),
    "hhinc_total": "Tot_Tot@G33",
}

PERSONAL_INCOME_BINS = [  # (column, lower, upper) weekly $
    ("P_Neg_Nil_income_Tot", 0, 0), ("P_1_149_Tot", 1, 150), ("P_150_299_Tot", 150, 300),
    ("P_300_399_Tot", 300, 400), ("P_400_499_Tot", 400, 500), ("P_500_649_Tot", 500, 650),
    ("P_650_799_Tot", 650, 800), ("P_800_999_Tot", 800, 1000), ("P_1000_1249_Tot", 1000, 1250),
    ("P_1250_1499_Tot", 1250, 1500), ("P_1500_1749_Tot", 1500, 1750), ("P_1750_1999_Tot", 1750, 2000),
    ("P_2000_2999_Tot", 2000, 3000), ("P_3000_3499_Tot", 3000, 3500), ("P_3500_more_Tot", 3500, None)]
HOUSEHOLD_INCOME_BINS = [
    ("Negative_Nil_income_Tot", 0, 0), ("HI_1_149_Tot", 1, 150), ("HI_150_299_Tot", 150, 300),
    ("HI_300_399_Tot", 300, 400), ("HI_400_499_Tot", 400, 500), ("HI_500_649_Tot", 500, 650),
    ("HI_650_799_Tot", 650, 800), ("HI_800_999_Tot", 800, 1000), ("HI_1000_1249_Tot", 1000, 1250),
    ("HI_1250_1499_Tot", 1250, 1500), ("HI_1500_1749_Tot", 1500, 1750), ("HI_1750_1999_Tot", 1750, 2000),
    ("HI_2000_2499_Tot", 2000, 2500), ("HI_2500_2999_Tot", 2500, 3000), ("HI_3000_3499_Tot", 3000, 3500),
    ("HI_3500_3999_Tot", 3500, 4000), ("HI_4000_more_Tot", 4000, None)]
AGE_SINGLE = [(f"Age_yr_{a}_P", a, a + 1) for a in range(80)] + [
    ("Age_yr_80_84_P", 80, 85), ("Age_yr_85_89_P", 85, 90), ("Age_yr_90_94_P", 90, 95),
    ("Age_yr_95_99_P", 95, 100), ("Age_yr_100_yr_over_P", 100, None)]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(cache: Path) -> dict[str, Path]:
    cache.mkdir(parents=True, exist_ok=True)
    paths = {}
    for key, (url, name, _) in SOURCES.items():
        p = cache / name
        if not p.exists():
            print(f"downloading {url}")
            with urllib.request.urlopen(url, timeout=900) as r, p.open("wb") as f:
                shutil.copyfileobj(r, f)
        paths[key] = p
    return paths


def xlsx_rows(path: Path, sheets=None):
    import openpyxl  # build-time only

    wb = openpyxl.load_workbook(path, read_only=True)
    for ws in wb.worksheets:
        if sheets and not any(ws.title == s for s in sheets):
            continue
        yield ws.title, ws.iter_rows(values_only=True)


def read_sed(path: Path) -> dict[str, tuple[str, str, float]]:
    out = {}
    for _, rows in xlsx_rows(path):
        header = next(rows)
        i_mb, i_code, i_name, i_state, i_area = (header.index(c) for c in (
            "MB_CODE_2021", header[1], header[2], "STATE_CODE_2021", "AREA_ALBERS_SQKM"))
        for r in rows:
            if r[i_state] == S["code"]:
                out[str(r[i_mb])] = (str(r[i_code]), r[i_name], float(r[i_area] or 0))
    return out


def read_mb_sa1(path: Path) -> dict[str, str]:
    out = {}
    for _, rows in xlsx_rows(path):
        header = next(rows)
        i_mb, i_sa1, i_state = header.index("MB_CODE_2021"), header.index("SA1_CODE_2021"), header.index("STATE_CODE_2021")
        for r in rows:
            if r[i_state] == S["code"]:
                out[str(r[i_mb])] = str(r[i_sa1])
    return out


def read_mb_counts(path: Path) -> dict[str, tuple[float, float]]:
    out = {}
    for title, rows in xlsx_rows(path, sheets=("Table 1", "Table 1.1")):
        header = None
        for r in rows:
            if header is None:
                if r and r[0] == "MB_CODE_2021":
                    header = r
                continue
            if r[0] is None or not str(r[0]).isdigit():
                continue
            out[str(r[0])] = (float(r[header.index("Dwelling")] or 0), float(r[header.index("Person")] or 0))
    return out


AMBIGUOUS = {"Total_Total", "Tot_Tot", "Total_P", "Tot_P", "P_Tot_Tot"}
DUPLICATES: set[str] = set()


def read_gcp(zip_path: Path, level: str) -> dict[str, dict[str, float]]:
    """Return {area_code: {column: value}} for TABLES. Ambiguous total names get an @Gxx suffix."""
    data: dict[str, dict[str, float]] = defaultdict(dict)
    seen: dict[str, str] = {}
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        for t in TABLES:
            name = next(n for n in names if n.endswith(f"2021Census_{t}_{S['abbr']}_{level}.csv"))
            with z.open(name) as f:
                reader = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig"))
                header = next(reader)
                keys = [f"{c}@{t[:3]}" if c in AMBIGUOUS else c for c in header[1:]]
                for i, k in enumerate(keys):
                    if k in seen and seen[k] != t:
                        DUPLICATES.add(k)
                        keys[i] = k = f"{k}@{t[:3]}"
                    seen.setdefault(k, t)
                for row in reader:
                    d = data[row[0]]
                    for key, val in zip(keys, row[1:]):
                        d[key] = float(val) if val not in ("", "..") else 0.0
    return data, {k: v[:3] for k, v in seen.items()}


def resolve(d: dict[str, float], spec) -> float:
    return sum(d[c] for c in (spec if isinstance(spec, tuple) else (spec,)))




def interp_median(bins, counts) -> float:
    total = sum(counts)
    half, run = total / 2, 0.0
    for (_, lo, hi), n in zip(bins, counts):
        if run + n >= half and n > 0:
            if hi is None or hi == lo:
                return float(lo)
            return lo + (half - run) / n * (hi - lo)
        run += n
    return float("nan")


def build(cache: Path) -> None:
    paths = fetch(cache)
    sed = read_sed(paths["sed_2025"])
    for other in ("sed_2022", "sed_2024"):
        o = read_sed(paths[other])
        same = {k: v[1] for k, v in o.items()} == {k: v[1] for k, v in sed.items()}
        print(f"{S['abbr']} {other} identical to sed_2025: {same}")
        if not same:
            raise SystemExit(f"{other} differs from SED 2025 for {S['abbr']}: check which edition matches {S['election']}")
    mb_sa1 = read_mb_sa1(paths["mb_2021"])
    counts = read_mb_counts(paths["mb_counts"])
    assert set(sed) == set(mb_sa1), f"SED and MB allocation files list different {S['abbr']} mesh blocks"

    # SA1 -> district weights
    parts: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))
    names = {}
    for mb, (code, name, area) in sed.items():
        dw, ps = counts.get(mb, (0.0, 0.0))
        cell = parts[mb_sa1[mb]][code]
        cell[0] += ps; cell[1] += dw; cell[2] += area
        # ABS prints VIC districts as "Name (Region)"; the commission's files use the bare name.
        names[code] = name.rsplit(" (", 1)[0] if S["abbr"] == "VIC" and name.endswith(")") and not name.startswith(("Migratory", "No usual")) else name

    def weights(sa1: str, primary: int, fallback: int) -> dict[str, float]:
        p = parts[sa1]
        for idx in (primary, fallback, 2):
            tot = sum(v[idx] for v in p.values())
            if tot > 0:
                return {c: v[idx] / tot for c, v in p.items() if v[idx] > 0}
        return {next(iter(p)): 1.0}

    wp = {s: weights(s, 0, 1) for s in parts}
    wd = {s: weights(s, 1, 0) for s in parts}

    gcp, owner = read_gcp(paths["gcp_sa1"], "SA1")
    ste_all, _ = read_gcp(paths["gcp_ste"], "STE")
    ste = ste_all[S["code"]]
    missing = set(gcp) - set(parts)
    assert not missing, f"GCP SA1s with no mesh blocks: {sorted(missing)[:5]}"

    needed = sorted({c for spec in COUNT_COLUMNS.values() for c in (spec if isinstance(spec, tuple) else (spec,))}
                    | {b[0] for b in PERSONAL_INCOME_BINS + HOUSEHOLD_INCOME_BINS + AGE_SINGLE})
    clash = DUPLICATES & set(needed)
    assert not clash, f"needed columns appear in more than one table: {clash}"
    agg: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for sa1, d in gcp.items():
        for col in needed:
            v = d[col]
            if not v:
                continue
            w = wd[sa1] if owner[col] in DWELLING_TABLES else wp[sa1]
            for code, share in w.items():
                agg[code][col] += v * share

    slugs = district_slugs()
    district_codes = sorted(c for c, n in names.items()
                            if n not in NON_DISTRICT and not n.startswith(("Migratory - Offshore", "No usual address")))
    assert len(district_codes) == S["districts"], len(district_codes)
    abs_names = {names[c] for c in district_codes}
    assert abs_names == set(slugs), (f"district names differ from {S['names']}: ABS only {sorted(abs_names - set(slugs))}, "
                                     f"commission only {sorted(set(slugs) - abs_names)}")

    area = defaultdict(float)
    for code, name, a in sed.values():
        area[code] += a

    OUT.mkdir(parents=True, exist_ok=True)
    # 1. SA1 -> district weights
    with (OUT / f"sa1_to_district_{S['election']}.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sa1_code_2021", "sed_code_2025", "district", "person_weight", "dwelling_weight"])
        for sa1 in sorted(parts):
            for code in sorted(set(wp[sa1]) | set(wd[sa1])):
                w.writerow([sa1, code, names[code], f"{wp[sa1].get(code, 0):.6f}", f"{wd[sa1].get(code, 0):.6f}"])

    # 2. counts
    count_rows, profile_rows = [], []
    for code in district_codes:
        a = agg[code]
        row = {"district": names[code], "slug": slugs[names[code]][0], "sed_code_2025": code,
               "area_sqkm": round(area[code], 2)}
        for k, spec in COUNT_COLUMNS.items():
            row[k] = round(resolve(a, spec), 1)
        count_rows.append(row)

        def pct(n, d):
            return round(100 * row[n] / d, 2) if d else None

        r = row
        p = {"district": r["district"], "slug": r["slug"], "sed_code_2025": code,
             "persons": round(r["persons"]), f"enrolment_{S['election']}": slugs[r["district"]][1],
             "area_sqkm": r["area_sqkm"], "density_per_sqkm": round(r["persons"] / r["area_sqkm"], 1)}
        ages = [a[c] for c, _, _ in AGE_SINGLE]
        adults = sum(n for (c, lo, _), n in zip(AGE_SINGLE, ages) if lo >= 18)
        def band(lo_, hi_):
            return round(100 * sum(n for (c, lo, _), n in zip(AGE_SINGLE, ages) if lo_ <= lo < hi_) / adults, 2)
        p.update({"median_age": round(interp_median(AGE_SINGLE, ages), 1),
                  "pct_adults_18_29": band(18, 30), "pct_adults_30_44": band(30, 45),
                  "pct_adults_45_64": band(45, 65), "pct_adults_65_plus": band(65, 999),
                  "pct_indigenous": pct("indigenous", r["persons"]),
                  "pct_citizens": pct("citizens", r["persons"]),
                  "pct_born_overseas": pct("born_overseas", r["born_australia"] + r["born_overseas"])})
        for k in COUNT_COLUMNS:
            if k.startswith("born_") and k not in ("born_australia", "born_overseas"):
                p[f"pct_{k}"] = pct(k, r["persons"])
        lang_stated = r["lang_english_only"] + r["lang_other"]
        p["pct_lang_english_only"] = pct("lang_english_only", lang_stated)
        for k in COUNT_COLUMNS:
            if k.startswith("lang_") and k not in ("lang_english_only", "lang_other"):
                p[f"pct_{k}"] = pct(k, lang_stated)
        rel_stated = r["rel_total"] - r["rel_not_stated"]
        for k in COUNT_COLUMNS:
            if k.startswith("rel_") and k not in ("rel_total", "rel_not_stated"):
                p[f"pct_{k}"] = pct(k, rel_stated)
        p["pct_yr12"] = pct("school_yr12", r["school_left_stated"])
        p["pct_bachelor_or_higher"] = round(100 * (r["qual_postgrad"] + r["qual_graddip"] + r["qual_bachelor"])
                                            / r["persons_15_plus"], 2)
        p["pct_postgrad"] = pct("qual_postgrad", r["persons_15_plus"])
        p["pct_adv_diploma"] = pct("qual_adv_diploma", r["persons_15_plus"])
        p["pct_cert_3_4"] = pct("qual_cert_3_4", r["persons_15_plus"])
        p["unemployment_rate"] = pct("lf_unemployed", r["lf_labour_force"])
        p["participation_rate"] = pct("lf_labour_force", r["lf_labour_force"] + r["lf_not_in_labour_force"])
        occ_stated = r["occ_total"] - r["occ_not_stated"]
        for k in COUNT_COLUMNS:
            if k.startswith("occ_") and k not in ("occ_total", "occ_not_stated"):
                p[f"pct_{k}"] = pct(k, occ_stated)
        p["median_personal_income_weekly"] = round(interp_median(
            PERSONAL_INCOME_BINS, [a[c] for c, _, _ in PERSONAL_INCOME_BINS]))
        hh_counts = [a[c] for c, _, _ in HOUSEHOLD_INCOME_BINS]
        hh_stated = sum(hh_counts)
        p["median_household_income_weekly"] = round(interp_median(HOUSEHOLD_INCOME_BINS, hh_counts))
        p["pct_households_income_under_650"] = round(100 * sum(hh_counts[:6]) / hh_stated, 2)
        p["pct_households_income_3000_plus"] = round(100 * sum(hh_counts[14:]) / hh_stated, 2)
        ten_stated = r["ten_total"] - r["ten_not_stated"]
        for k in ("ten_owned_outright", "ten_mortgage", "ten_rented", "ten_social_housing"):
            p[f"pct_{k}"] = pct(k, ten_stated)
        p["pct_flat_apartment"] = pct("opd_flat_apartment", r["opd_dwellings"])
        p["avg_household_size"] = round(r["opd_persons"] / r["opd_dwellings"], 2)
        p["pct_lone_person_households"] = pct("hh_lone_person", r["hh_total"])
        p["pct_one_parent_families"] = pct("families_one_parent", r["families_total"])
        p["pct_couple_families_children_u15"] = pct("families_couple_children_u15", r["families_total"])
        p["pct_moved_in_5yrs"] = pct("moved_5yr_different", r["moved_5yr_same"] + r["moved_5yr_different"])
        profile_rows.append(p)

    for name_, rows in (("district_counts.csv", count_rows), ("district_profiles.csv", profile_rows)):
        with (OUT / name_).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    # 3. reconciliation to the ABS state totals
    recon = {}
    for k, spec in COUNT_COLUMNS.items():
        dist = sum(r[k] for r in count_rows)
        allsa1 = sum(resolve(d, spec) for d in gcp.values())
        state = resolve(ste, spec)
        recon[k] = {"districts": round(dist, 1), "all_sa1": round(allsa1, 1), f"abs_{S['abbr'].lower()}_total": state,
                    "non_district": round(allsa1 - dist, 1),
                    "sa1_vs_state_pct": round(100 * (allsa1 - state) / state, 3) if state else None}
    ste_medians = {}
    with zipfile.ZipFile(paths["gcp_ste"]) as z:
        name = next(n for n in z.namelist() if n.endswith(f"2021Census_G02_{S['abbr']}_STE.csv"))
        with z.open(name) as f:
            ste_medians = next(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))
    method_check = {
        "median_age": [round(interp_median(AGE_SINGLE, [ste[c] for c, _, _ in AGE_SINGLE]), 1),
                       float(ste_medians["Median_age_persons"])],
        "median_personal_income_weekly": [round(interp_median(PERSONAL_INCOME_BINS, [ste[c] for c, _, _ in PERSONAL_INCOME_BINS])),
                                          float(ste_medians["Median_tot_prsnl_inc_weekly"])],
        "median_household_income_weekly": [round(interp_median(HOUSEHOLD_INCOME_BINS, [ste[c] for c, _, _ in HOUSEHOLD_INCOME_BINS])),
                                           float(ste_medians["Median_tot_hhd_inc_weekly"])],
    }
    split = sum(1 for s in parts if len(wp[s]) > 1)
    manifest = {
        "built": date.today().isoformat(),
        "census": "2021 Census of Population and Housing (place of usual residence)",
        "boundaries": S["boundaries"],
        "licence": "CC BY 4.0. Source: Australian Bureau of Statistics. Derived (re-aggregated) by this project; ABS does not endorse it.",
        "sources": {k: {"url": SOURCES[k][0], "file": SOURCES[k][1], "description": SOURCES[k][2],
                        "sha256": sha256(paths[k]), "bytes": paths[k].stat().st_size} for k in SOURCES},
        "method": {
            "allocation": f"MB 2021 -> SED 2025 (identical to SED 2022/2024 for {S['abbr']}); SA1 split by MB persons "
                          "(person tables) or MB dwellings (tables " + ", ".join(sorted(DWELLING_TABLES)) + ")",
            "sa1_count": len(parts), "sa1_split_across_districts": split,
            "medians": "linear interpolation within the published bins; ABS medians use unbinned data",
            f"median_method_check_{S['abbr'].lower()}": {k: {"interpolated": v[0], "abs_published": v[1]} for k, v in method_check.items()},
            "perturbation": "ABS perturbs every cell, so summed SA1 cells differ slightly from the published state total",
        },
        "reconciliation": recon,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"split_sa1": split, "method_check": method_check}, indent=2))


def district_slugs() -> dict[str, tuple[str, int]]:
    """{district name as ABS prints it: (slug, enrolment)} from the electoral commission's files."""
    slugs = {}
    if S["abbr"] == "NSW":
        with TURNOUT_2023.open() as f:
            for r in csv.DictReader(f):
                slugs[r["district"]] = (r["slug"], int(r["enrolment"]))
        return slugs
    with VIC_ENROLMENT_2026.open() as f:
        enrol = {r["geography_name"]: int(r["enrolled_electors"]) for r in csv.DictReader(f) if r["geography_type"] == "district"}
    with VIC_RESULTS_2026.open() as f:
        for r in csv.DictReader(f):
            slugs[r["district_name"]] = (r["district_id"], enrol[r["district_name"]])
    return slugs


def select_state(key: str) -> None:
    global S, OUT, NON_DISTRICT
    S = STATES[key]
    OUT = S["out"]
    SOURCES.update(state_sources(S["abbr"]))
    NON_DISTRICT = {f"Migratory - Offshore - Shipping ({S['abbr']})", f"No usual address ({S['abbr']})"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", choices=sorted(STATES), default="nsw")
    ap.add_argument("--cache", type=Path, required=True, help="folder for the ABS downloads")
    a = ap.parse_args()
    select_state(a.state)
    build(a.cache)
