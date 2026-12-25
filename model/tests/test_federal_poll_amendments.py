"""Federal poll amendments: fixes and additions checked at the pollsters' releases survive the weekly re-parse."""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("parse_federal_polls", REPO / "model/scripts/parse_federal_polls.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
POLLS = REPO / "data/federal/polls"


def _as_wikipedia(df: pd.DataFrame) -> pd.DataFrame:
    """The committed poll file as Wikipedia printed it on 25 December 2026: the Roy Morgan start date
    unfixed and no RedBridge/Accent December MRP."""
    w = df[~((df.pollster == "RedBridge") & (df.sample_size == 4461))].copy()
    w.loc[(w.pollster == "Roy Morgan") & (w.fieldwork_end == "2026-12-13"), "fieldwork_start"] = "2026-11-01"
    return w


def test_committed_poll_file_already_carries_the_amendments():
    df = pd.read_csv(POLLS / "federal_2028_polls.csv")
    assert P.apply_amendments(df, 2028, POLLS).equals(df.sort_values(
        ["fieldwork_end", "pollster"], ascending=[False, True]).reset_index(drop=True))


def test_amendments_apply_once_to_a_fresh_parse():
    df = pd.read_csv(POLLS / "federal_2028_polls.csv")
    out = P.apply_amendments(_as_wikipedia(df), 2028, POLLS)
    rm = out[(out.pollster == "Roy Morgan") & (out.fieldwork_end == "2026-12-13")]
    assert rm.fieldwork_start.tolist() == ["2026-11-30"]
    mrp = out[(out.pollster == "RedBridge") & (out.sample_size == 4461)]
    assert len(mrp) == 1 and mrp.iloc[0][["alp", "lnp", "grn", "onp", "oth"]].tolist() == [25, 26, 13, 27, 9]
    assert len(out) == len(df)
    assert P.apply_amendments(out, 2028, POLLS).equals(out)


def test_amendments_stand_down_once_wikipedia_is_corrected(tmp_path):
    for f in POLLS.glob("federal_2028_polls_*.csv"):
        shutil.copy(f, tmp_path / f.name)
    df = pd.read_csv(POLLS / "federal_2028_polls.csv")
    wiki = df.copy()  # Wikipedia now prints the right date and the MRP (pollster read as "RedBridge")
    out = P.apply_amendments(wiki, 2028, tmp_path)
    assert len(out) == len(df)
    # a third value on Wikipedia is left alone rather than overwritten
    wiki.loc[(wiki.pollster == "Roy Morgan") & (wiki.fieldwork_end == "2026-12-13"), "fieldwork_start"] = "2026-12-01"
    out = P.apply_amendments(wiki, 2028, tmp_path)
    assert out.loc[(out.pollster == "Roy Morgan") & (out.fieldwork_end == "2026-12-13"), "fieldwork_start"].item() == "2026-12-01"


def test_mrp_seat_file():
    s = pd.read_csv(POLLS / "federal_2028_mrp_seats.csv")
    assert set(s.party) <= {"alp", "lnp", "grn", "onp", "oth"}
    assert s.seats.notna().any() and (s.seats.notna() | s.seats_low.notna()).all()
    assert not ((s.seats < s.seats_low) | (s.seats > s.seats_high) | (s.seats_low > s.seats_high)).any()
    assert (s.groupby(["pollster", "fieldwork_end"]).seats.sum() <= 150).all()
    assert set(s.groupby("pollster").fieldwork_end.nunique()) == {2}  # December and one earlier release each
    assert not s.duplicated(["pollster", "fieldwork_end", "party"]).any()
