"""NSW 2021 Census district profiles: 93 districts on the 2023 boundaries, reconciled to ABS."""
from pathlib import Path

import pandas as pd

from elections_engine.jurisdictions.nsw import census as C
from elections_engine.jurisdictions.nsw import results as R

REPO = Path(__file__).resolve().parents[2]


def test_ninety_three_districts_match_nswec_2023():
    p = C.district_profiles(REPO)
    t = R.turnout(REPO, 2023)
    assert len(p) == 93 and p.slug.is_unique
    assert set(p.slug) == set(t.slug) and set(p.district) == set(t.district)
    assert (p.enrolment_2023.values == t.set_index("slug").loc[p.slug, "enrolment"].values).all()


def test_sa1_weights_sum_to_one():
    w = C.sa1_weights(REPO)
    for col in ("person_weight", "dwelling_weight"):
        assert (w.groupby("sa1_code_2021")[col].sum() - 1).abs().max() < 1e-5


def test_counts_reconcile_to_abs_state_totals():
    m, c = C.manifest(REPO), C.district_counts(REPO)
    for k, v in m["reconciliation"].items():
        # districts plus the two non-district ABS areas equal the sum of every SA1 cell
        assert abs(c[k].sum() + v["non_district"] - v["all_sa1"]) < 1
    for k in ("persons", "citizens", "born_overseas", "persons_15_plus", "lf_labour_force",
              "rel_christian", "rel_none_secular", "qual_bachelor", "opd_dwellings", "ten_rented"):
        v = m["reconciliation"][k]
        assert abs(v["all_sa1"] - v["abs_nsw_total"]) / v["abs_nsw_total"] < 2e-4, k
    assert abs(c.persons.sum() - 8_061_089) < 2


def test_interpolated_medians_match_abs_for_nsw():
    for k, v in C.manifest(REPO)["method"]["median_method_check_nsw"].items():
        assert abs(v["interpolated"] - v["abs_published"]) <= 1, k


def test_profile_values_are_in_range():
    p = C.district_profiles(REPO)
    pct = [c for c in p.columns if c.startswith("pct_") or c.endswith("_rate")]
    assert p[pct].notna().all().all()
    assert ((p[pct] >= 0) & (p[pct] <= 100)).all().all()
    adults = p[["pct_adults_18_29", "pct_adults_30_44", "pct_adults_45_64", "pct_adults_65_plus"]].sum(axis=1)
    assert (adults - 100).abs().max() < 0.05
    assert p.median_age.between(25, 60).all()
    assert (p.persons / p.enrolment_2023).between(1.1, 2.2).all()
