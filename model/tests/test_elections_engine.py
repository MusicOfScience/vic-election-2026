"""Shared engine package: rules files, refusal of unsupported counts, old import paths."""
from pathlib import Path

import numpy as np
import pytest

from elections_engine.rules import load_rules
from elections_engine.simulate import require_supported

MODEL = Path(__file__).resolve().parents[1]


def test_vic_rules_match_the_2026_model():
    rules = load_rules("vic")
    assert rules.assembly["seats"] == 88 and rules.assembly["majority"] == 45
    assert rules.assembly["preferences"] == "compulsory"
    assert rules.council["seats_per_region"] == 5 and rules.council["exhaustion_per_transfer"] == 0.15
    assert rules.federal_before(2026) == 2025 and rules.federal_before(2014) == 2013
    assert rules.flow_dir(MODEL) == MODEL / "data/engine_v2/aec_flows"
    assert rules.council_quota(600.0, 5) == pytest.approx(100.0)
    require_supported(rules)


def test_nsw_rules_run_with_fitted_exhaustion():
    rules = load_rules("nsw")
    assert rules.assembly["seats"] == 93 and rules.assembly["majority"] == 47
    assert rules.assembly["preferences"] == "optional"
    assert rules.council["seats_per_region"] == 21
    assert rules.council_quota(2200.0, 21) == pytest.approx(100.0)
    require_supported(rules)


def test_optional_preferences_without_fitted_exhaustion_are_refused():
    from elections_engine.rules import Rules
    raw = dict(load_rules("nsw").raw)
    raw["assembly"] = dict(raw["assembly"], exhaustion_per_transfer=None)
    with pytest.raises(NotImplementedError, match="fitted exhaustion"):
        require_supported(Rules("nsw", "New South Wales", raw))


def test_old_engine_imports_resolve_to_the_shared_package():
    from vicforecast.engine import cycles, flows, simulate
    import elections_engine.flows
    import elections_engine.jurisdictions.vic.cycles
    import elections_engine.simulate

    assert flows is elections_engine.flows
    assert simulate is elections_engine.simulate
    assert cycles is elections_engine.jurisdictions.vic.cycles


def test_flow_fit_reads_the_rules_flow_directory():
    from elections_engine.flows import affinity_matrix, fit_spatial_flows

    rules = load_rules("vic")
    params = fit_spatial_flows(rules.flow_dir(MODEL), rules.federal_before(2026), state=rules.flows["state"])
    L = affinity_matrix(params)
    assert params["observations"] > 0 and np.isfinite(L).all()
