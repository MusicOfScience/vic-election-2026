"""ABS 2021 Census profiles for the 93 NSW districts on the 2023 boundaries.

Built by ``model/scripts/build_census_profiles.py --state nsw`` from SA1 tables and mesh-block
weights; sources, licence and the reconciliation to ABS state totals are in
``data/nsw/census/2021/manifest.json`` and ``data/nsw/SOURCES.md``. Read-only.
"""
from __future__ import annotations

import json

import pandas as pd

from .results import data_root

CENSUS_YEAR = 2021


def _dir(repo_root):
    return data_root(repo_root) / f"census/{CENSUS_YEAR}"


def district_profiles(repo_root) -> pd.DataFrame:
    """One row per district: shares (pct_*), rates, medians, density. Keyed by ``slug``."""
    return pd.read_csv(_dir(repo_root) / "district_profiles.csv", dtype={"sed_code_2025": str})


def district_counts(repo_root) -> pd.DataFrame:
    """The allocated Census counts behind the profiles (fractional where an SA1 is split)."""
    return pd.read_csv(_dir(repo_root) / "district_counts.csv", dtype={"sed_code_2025": str})


def sa1_weights(repo_root) -> pd.DataFrame:
    """SA1 2021 to 2023-district weights (persons and dwellings)."""
    return pd.read_csv(_dir(repo_root) / "sa1_to_district_2023.csv",
                       dtype={"sa1_code_2021": str, "sed_code_2025": str})


def manifest(repo_root) -> dict:
    return json.loads((_dir(repo_root) / "manifest.json").read_text())
