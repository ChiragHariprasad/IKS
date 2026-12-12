"""Unit tests for F01 USNO EOP integration and F05 profile coverage partition invariants."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.profiles.models import CoverageSummary

ROOT = Path(__file__).resolve().parents[2]


def test_eop_metadata_distinguishes_pole_offsets_from_nutation():
    from beyond_panchanga.provenance.models import _collect_skyfield_eop_metadata

    usage = _collect_skyfield_eop_metadata(ROOT)["eop_product_usage"]
    assert "not applied" in usage["celestial_pole_offsets_dx_dy"].lower()
    assert "iau2000a" in usage["theoretical_nutation_model"].lower()


def test_coverage_summary_partition_all_profiles():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    profiles = reg.list_profiles()
    assert len(profiles) == 13
    for prof in profiles:
        s = prof.completeness_summary()
        sc = s["status_counts"]
        cov = CoverageSummary(
            required_total=s["total_fields"],
            documented=sc["documented"],
            inferred=sc["inferred"],
            disputed=sc["disputed"],
            experimental_assumption=sc["experimental_assumption"],
            unresolved=sc["unresolved"],
            resolved_fields=s["resolved_fields"],
            evidence_coverage_ratio=s["evidence_coverage_ratio"],
            primary_documented_fraction=s["primary_documented_fraction"],
        )
        assert (
            cov.documented
            + cov.inferred
            + cov.disputed
            + cov.experimental_assumption
            + cov.unresolved
            + cov.missing
        ) == cov.required_total

    gen = reg.get("modern_de440_generic_0833_v1").completeness_summary()
    assert gen["total_fields"] == 14
    assert gen["status_counts"]["documented"] == 12
    assert gen["status_counts"]["experimental_assumption"] == 2
    assert gen["primary_documented_fraction"] == pytest.approx(round(12 / 14, 4), abs=1e-6)

    strict = reg.get("arya_paksa_strict_v1").completeness_summary()
    assert strict["total_fields"] == 36
    assert strict["status_counts"]["unresolved"] == 4
    assert strict["resolved_fields"] == 32


def test_coverage_summary_rejects_mismatched_partition():
    with pytest.raises(ValueError, match="partition mismatch"):
        CoverageSummary(
            required_total=14,
            documented=12,
            inferred=0,
            disputed=0,
            experimental_assumption=0,
            unresolved=0,
            resolved_fields=12,
            evidence_coverage_ratio=0.8571,
            primary_documented_fraction=0.8571,
        )


def test_usno_finals2000a_dut1_window_and_de440_timescale():
    dut_path = ROOT / "data" / "eop" / "dut1_window.json"
    assert dut_path.exists(), "Missing pinned USNO finals2000A summary dut1_window.json"
    dut = json.loads(dut_path.read_text(encoding="utf-8"))
    assert dut["n_days"] == 365
    assert dut["dut1_min_s"] < 0.0 < dut["dut1_max_s"]
    assert dut["dT_max_s"] > 69.184

    de440 = get_engine("skyfield_de440s", ROOT)
    t_start = de440.ts.utc(2026, 3, 22, 0, 0, 0)
    assert float(t_start.dut1) == pytest.approx(float(dut["dut1_on_2026_03_22_s"]), abs=1e-4)
    t_dec = de440.ts.utc(2026, 12, 3, 0, 0, 0)
    assert float(t_dec.dut1) < 0.0
