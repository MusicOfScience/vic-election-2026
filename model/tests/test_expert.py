from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model/src"))

from elections_engine import expert as E  # noqa: E402


def test_mrp_matrix_gives_the_projected_party_its_chance():
    fams = ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"]
    model = np.array([[0.5, 0.3, 0.1, 0.1, 0.0]])
    m = E.mrp_matrix(["LIB_NAT"], np.array([0.8]), model, fams)
    assert np.isclose(m[0, 1], 0.8) and np.isclose(m.sum(), 1)
    assert np.isclose(m[0, 0] / m[0, 2], 5)          # the rest keeps the model's proportions
    assert np.allclose(E.blend(model, m, 0.0), model)


def test_vic2026_mrp_beats_the_model_and_the_weight_is_below_the_fitted_one():
    t = E.vic2026_mrp_test(ROOT)
    assert t["districts"] == 88
    assert t["mrp_alone"]["log_loss"] < t["model_alone"]["log_loss"]
    assert t["at_weight_used"]["log_loss"] < t["model_alone"]["log_loss"]
    assert E.MRP_WEIGHT <= min(t["leave_one_region_out"]["weights"].values())


def test_no_nsw_mrp_yet_means_no_blend():
    assert E.nsw_mrp(ROOT) is None
