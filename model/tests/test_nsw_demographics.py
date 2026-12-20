import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine.jurisdictions.nsw import demographics as D  # noqa: E402


def test_vic_profiles_cover_the_88_districts():
    p = pd.read_csv(ROOT / D.VIC_PROFILES)
    r = pd.read_csv(ROOT / D.VIC_RESULTS)
    assert len(p) == 88 and set(p.slug) == set(r.district_id)
    m = json.loads((ROOT / "data/vic/census/2021/manifest.json").read_text())
    assert abs(m["reconciliation"]["persons"]["sa1_vs_state_pct"]) < 0.05


def test_vic_onp_test_passes_its_rule():
    t = D.vic_test(ROOT)
    m = t["models"]
    assert t["districts"] == 88 and t["adopt"]
    assert m["M2_old_map_plus_demographics"]["rmse_pts"] < 0.9 * m["M1_old_map"]["rmse_pts"]
    assert all(v["same_sign_all_folds"] for v in m["M2_old_map_plus_demographics"]["coefficients"].values())


def test_nsw_pattern_is_centred_and_complete():
    p = D.nsw_onp_pattern(ROOT)
    prof = pd.read_csv(ROOT / D.NSW_PROFILES).set_index("slug")
    w = prof.enrolment_2023.reindex(p.index).astype(float)
    assert len(p) == 93 and p.notna().all()
    assert abs(float((np.exp(p) * w).sum() / w.sum()) - 1) < 1e-9
