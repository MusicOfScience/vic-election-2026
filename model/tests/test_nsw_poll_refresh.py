"""The weekly NSW poll refresh only adds polls, and reads the Assembly voting-intention table as transcribed."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("bs4")
pytest.importorskip("lxml")

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("parse_nsw_polls", REPO / "model/scripts/parse_nsw_polls.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

ROW = ("<tr><td>{date}</td><td>{firm}<sup>[1]</sup></td><td>—</td><td>{n}</td><td>—</td>"
       "<td>{alp}%</td><td>{lnp}%</td><td>{grn}%</td><td>{onp}%</td>{oth}"
       "<td>{t1}</td><td>{t2}</td><td>{t3}</td></tr>")
HEAD = ("<tr><th rowspan='2'>Date</th><th rowspan='2'>Polling firm</th><th rowspan='2'>Client</th>"
        "<th rowspan='2'>Sample size</th><th rowspan='2'>Margin of error</th><th colspan='6'>Primary vote</th>"
        "<th colspan='3'>2PP vote</th></tr><tr><th>ALP</th><th>L/NP</th><th>GRN</th><th>ONP</th><th>IND</th>"
        "<th>Others</th><th>ALP</th><th>L/NP</th><th>ONP</th></tr>")


def page(rows: str) -> str:
    council = ("<h3>Legislative Council</h3><table><tr><th>Date</th><th>Polling firm</th><th>Primary vote</th></tr>"
               "<tr><td>1 Dec 2026</td><td>Nobody</td><td>1</td></tr></table>")
    return (f"<html><body><h2>Voting intention</h2><h3>Legislative Assembly</h3><table>{HEAD}{rows}</table>"
            f"{council}</body></html>")


def test_reads_assembly_table_merged_others_and_labor_coalition_2pp():
    rows = "".join([
        # One poll printed three times, once per two-party pairing; IND and Others merged into one cell.
        ROW.format(date="14–16 Dec 2026", firm="Roy Morgan", n="2,050", alp=28, lnp=23, grn=14, onp=24,
                   oth="<td colspan='2'>11%</td>", t1="—", t2="—", t3="—").replace("<td>—</td><td>—</td><td>—</td></tr>",
                                                                                  "<td>58%</td><td>—</td><td>42%</td></tr>"),
        ROW.format(date="14–16 Dec 2026", firm="Roy Morgan", n="2,050", alp=28, lnp=23, grn=14, onp=24,
                   oth="<td colspan='2'>11%</td>", t1="52%", t2="48%", t3="—"),
        ROW.format(date="June 2025", firm="Redbridge/Accent", n="—", alp=43, lnp=32, grn=10, onp=2,
                   oth="<td>5%</td><td>8%</td>", t1="58.5%", t2="41.5%", t3="—"),
    ])
    p = m.parse_page(page(rows))
    assert len(p) == 2
    rm = p.iloc[0]
    assert (rm.pollster, rm.fieldwork_start, rm.fieldwork_end) == ("Roy Morgan", "2026-12-14", "2026-12-16")
    assert (rm.sample_size, rm.alp, rm.lnp, rm.grn, rm.onp, rm.oth) == (2050, 28, 23, 14, 24, 11)
    assert (rm.tpp_alp, rm.tpp_lnp) == (52, 48)
    rb = p.iloc[1]
    assert rb.fieldwork_start is None and rb.fieldwork_end == "2025-06-30" and rb.oth == 13


def test_merge_only_adds_and_keeps_file_rows_untouched():
    existing = pd.DataFrame([
        {"fieldwork_start": "2026-12-08", "fieldwork_end": "2026-12-09", "pollster": "Roy Morgan", "sample_size": 2118,
         "mode": None, "alp": 29, "lnp": 22.5, "grn": 14.5, "onp": 23, "oth": 11, "tpp_alp": 52.5, "tpp_lnp": 47.5,
         "source_page": m.SOURCE, "notes": "hand note"},
        {"fieldwork_start": "2026-11-30", "fieldwork_end": "2026-12-06", "pollster": "Newspoll", "sample_size": 1020,
         "mode": None, "alp": 33, "lnp": 21, "grn": 12, "onp": 27, "oth": 7, "tpp_alp": 58.8, "tpp_lnp": 41.2,
         "source_page": m.SOURCE, "notes": None},
    ])
    parsed = pd.DataFrame([
        # Same Roy Morgan poll, different 2PP printed: still the same poll, the file row is not changed.
        {**existing.iloc[0].to_dict(), "tpp_alp": 53, "tpp_lnp": 47, "notes": m.NOTE},
        # Newspoll with the end date moved by Wikipedia by two days, same primaries: same poll.
        {**existing.iloc[1].to_dict(), "fieldwork_end": "2026-12-08", "notes": m.NOTE},
        {"fieldwork_start": "2026-12-14", "fieldwork_end": "2026-12-16", "pollster": "Roy Morgan", "sample_size": 2050,
         "mode": None, "alp": 28, "lnp": 23, "grn": 14, "onp": 24, "oth": 11, "tpp_alp": 52, "tpp_lnp": 48,
         "source_page": m.SOURCE, "notes": m.NOTE},
    ])
    merged, new, missing = m.merge(existing, parsed)
    assert list(new.fieldwork_end) == ["2026-12-16"] and missing.empty
    assert len(merged) == 3 and merged.iloc[0].fieldwork_end == "2026-12-16"
    pd.testing.assert_frame_equal(merged.iloc[1:].reset_index(drop=True), existing)


def test_committed_file_parses_with_the_same_columns():
    existing = pd.read_csv(m.POLLS, dtype={"fieldwork_start": str, "fieldwork_end": str})
    assert list(existing.columns) == ["fieldwork_start", "fieldwork_end", "pollster", "sample_size", "mode", "alp", "lnp",
                                      "grn", "onp", "oth", "tpp_alp", "tpp_lnp", "source_page", "notes"]
