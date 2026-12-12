"""Unit tests for P1 upgrades: VerifierConfig, B5 Bundle-Safe Shapley, 4-outcome scoring, and E7 quantization."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.attribution import run_exact_bundle_shapley, score_attribution_outcomes
from beyond_panchanga.benchmark.diagnostics import _fit_uniform_normal_nll
from beyond_panchanga.benchmark.repro_runner import quantize_value
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations
from beyond_panchanga.verification import VerifierConfig, evaluate_verifier_on_engine, tolerance_for

ROOT = Path(__file__).resolve().parents[2]


def test_tolerance_for_calibration():
    assert tolerance_for("skyfield_de440s", "skyfield_de440s", "UT") == pytest.approx(0.0001)
    assert tolerance_for("skyfield_de440s", "astronomy_engine_vsop", "TT") == pytest.approx(4.0 / 3600.0)
    assert tolerance_for("skyfield_de440s", "astronomy_engine_vsop", "UT") == pytest.approx(6.0 / 3600.0)


def test_sidereal_time_conversion_uses_epoch_specific_leap_seconds():
    from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
    from beyond_panchanga.time import utc_to_tt_jd

    profile = ProfileRegistry(ROOT / "data" / "profiles").get("imd_pac_variable_ayanamsa_de440_v1")
    utc_jd = 2451545.0
    assert ayanamsa_deg(profile, utc_jd, scale="UT") == ayanamsa_deg(profile, utc_to_tt_jd(utc_jd), scale="TT")


def test_verifier_config_alignment_blocks_false_positives():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    locs = load_benchmark_locations(ROOT)
    central = locs["IMD_Central_Station"]
    de440 = get_engine("skyfield_de440s", ROOT)
    imd = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    purn = reg.get("modern_de440_purnimanta_v1")
    dates = [date(2026, 3, 22), date(2026, 5, 17)]

    det_full, _ = evaluate_verifier_on_engine(
        de440, de440, purn, imd, dates, central, config=VerifierConfig()
    )
    assert not det_full

    det_no_align, _ = evaluate_verifier_on_engine(
        de440,
        de440,
        purn,
        imd,
        dates,
        central,
        config=VerifierConfig(capability_alignment=False),
    )
    assert isinstance(det_no_align, bool)


def test_bundle_safe_shapley_and_four_outcome_scoring():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    locs = load_benchmark_locations(ROOT)
    imd = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    purn = reg.get("modern_de440_purnimanta_v1")
    saura = reg.get("saura_paksa_burgess_v1")

    # Coupled real-almanac case 2026-12-24: IMD Central vs Delhi Purnimanta
    jd_dec24 = gregorian_to_jd(2026, 12, 24.0) + 0.25
    sh = run_exact_bundle_shapley(
        ROOT, "TEST-SHAP", imd, purn, "daily_critical_instant", jd_dec24, locs["IMD_Central_Station"], location_b=locs["Delhi"]
    )
    assert not sh["abstained"]
    assert not sh["false_hybrid_created"]
    assert abs(sh["efficiency_residual_sec"]) < 1e-6
    assert abs(sum(sh["shapley_values_sec"].values()) - sh["joint_delta"]) < 1e-6

    # Cross-bundle Saura vs IMD must abstain cleanly with zero invalid hybrids
    sh_block = run_exact_bundle_shapley(
        ROOT, "TEST-SHAP-BLK", saura, imd, "daily_critical_instant", jd_dec24, locs["IMD_Central_Station"]
    )
    assert sh_block["abstained"]
    assert sh_block["identifiability_status"] == "joint_compound_not_identifiable"
    assert not sh_block["false_hybrid_created"]

    scored = score_attribution_outcomes(["correct", "correct", "abstain", "invalid_hybrid"])
    assert scored["coverage"] == pytest.approx(0.75)
    assert scored["selective_accuracy"] == pytest.approx(2.0 / 3.0)
    assert scored["overall_accuracy"] == pytest.approx(0.5)
    assert scored["invalid_hybrid_rate"] == pytest.approx(0.25)


def test_quantize_value_preserves_structure():
    rec = {"jd_ut": 2461121.5123456789012, "angle": 12.3456789012, "nested": [{"sunrise_jd_ut": 2461121.25111111111}]}
    q = quantize_value(rec)
    assert q["jd_ut"] == round(rec["jd_ut"], 9)
    assert q["angle"] == round(rec["angle"], 8)
    assert q["nested"][0]["sunrise_jd_ut"] == round(rec["nested"][0]["sunrise_jd_ut"], 9)


def test_semantic_comparison_detects_boundary_and_label_differences():
    from beyond_panchanga.benchmark.repro_runner import compare_records

    left = [{"event": {"jd_ut": 2461121.5, "name": "Caturthī"}}]
    near = [{"event": {"jd_ut": 2461121.500000005, "name": "Caturthī"}}]
    assert compare_records(left, near, {"[0].event.jd_ut": 1e-8}) == []
    near[0]["event"]["name"] = "Pañcamī"
    assert compare_records(left, near, {"[0].event.jd_ut": 1e-8}) == ["[0].event.name"]
    assert compare_records(left, near, {}) == ["[0].event.jd_ut", "[0].event.name"]


def test_attribution_abstains_when_counterfactual_event_is_missing(monkeypatch):
    from beyond_panchanga.attribution import graph

    reg = ProfileRegistry(ROOT / "data" / "profiles")
    profile = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    location = load_benchmark_locations(ROOT)["IMD_Central_Station"]
    monkeypatch.setattr(graph, "_eval_profile_metric", lambda *args: (None, "NONE"))
    args = (ROOT, "missing", profile, profile, "tithi_boundary", 2461122.0, location)
    for result in (graph.run_heldout_bundle_attribution(*args), graph.run_exact_bundle_shapley(*args)):
        assert result["abstained"]
        assert result["identifiability_status"] == "event_unavailable"
        assert result["interaction_residual" if "interaction_residual" in result else "efficiency_residual_sec"] is None


def test_attribution_abstains_when_only_intermediate_event_is_missing(monkeypatch):
    from beyond_panchanga.attribution import graph

    reg = ProfileRegistry(ROOT / "data" / "profiles")
    a = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    b = reg.get("modern_de440_purnimanta_v1")
    location = load_benchmark_locations(ROOT)["IMD_Central_Station"]
    args = (ROOT, "missing-intermediate", a, b, "tithi_boundary", 2461122.0, location)
    results = iter([(1.0, "A"), (2.0, "B"), (None, "NONE")])
    monkeypatch.setattr(graph, "_eval_profile_metric", lambda *args: next(results))
    assert graph.run_heldout_bundle_attribution(*args)["identifiability_status"] == "event_unavailable"
    results = iter([(1.0, "A"), (None, "NONE")])
    assert graph.run_exact_bundle_shapley(*args)["identifiability_status"] == "event_unavailable"


def test_uniform_normal_nll_bootstrap_and_binomial_tail():
    rng = np.random.default_rng(42)
    synth = rng.uniform(-30.0, 30.0, size=360) - 3.5 + rng.normal(0.0, 2.5, size=360)
    res = _fit_uniform_normal_nll(synth, half_width=30.0, n_bootstrap=200)
    assert res["shift_s"] < -2.0
    assert 0.0 <= res["p_shift_boot"] <= 1.0
    assert res["p_shift_boot"] < 0.05
    assert res["neg_exceed_half_width"] > res["pos_exceed_half_width"]
    assert res["binomial_tail_p"] < 0.05
    assert set(res["half_width_sensitivity"].keys()) == {"H_29.5", "H_30.0", "H_30.5"}
