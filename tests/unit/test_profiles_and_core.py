from datetime import date
from pathlib import Path

import pytest

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.attribution import run_compatibility_attribution
from beyond_panchanga.calendar import evaluate_civil_day, karana_name_from_slot, tithi_label_from_index
from beyond_panchanga.profiles import ProfileRegistry, ProfileStatus
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time import gregorian_to_jd, julian_calendar_to_jd, load_benchmark_locations, wrap_360

ROOT = Path(__file__).resolve().parents[2]


def test_profile_completeness_gate():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    strict = reg.get("arya_paksa_strict_v1")
    summary = strict.completeness_summary()
    assert len(summary["unresolved_paths"]) == 4
    bad = strict.model_dump()
    bad["status"] = ProfileStatus.COMPLETE.value
    with pytest.raises(ValueError, match="unresolved fields"):
        CalendarProfile.model_validate(bad)


def test_compatibility_blocks_invalid_hybrid():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    ok, msg = reg.check_hybrid_admissibility(
        "arya_paksa_commentary_v1", "saura_paksa_burgess_v1", ["constants.moon_apogee_revolutions"]
    )
    assert not ok
    assert "incompatible coupled parameter bundles" in msg or "No source-documented" in msg


def test_kaliyuga_ahargana_matches_imd_1948se():
    jd_kali_0h = julian_calendar_to_jd(-3101, 2, 18.0)
    assert jd_kali_0h == pytest.approx(588465.5, abs=1e-9)
    jd_2026_03_22 = gregorian_to_jd(2026, 3, 22.0)
    assert jd_2026_03_22 == pytest.approx(2461121.5, abs=1e-9)
    assert int(round(jd_2026_03_22 - jd_kali_0h)) == 1872656


def test_karana_slot_mapping_boundaries():
    assert karana_name_from_slot(1, "surya_siddhanta_2_67_69") == "Kiṃstughna"
    assert karana_name_from_slot(2, "surya_siddhanta_2_67_69") == "Bava"
    assert karana_name_from_slot(57, "surya_siddhanta_2_67_69") == "Viṣṭi"
    assert karana_name_from_slot(58, "surya_siddhanta_2_67_69") == "Śakuni"
    assert karana_name_from_slot(59, "surya_siddhanta_2_67_69") == "Catuṣpada"
    assert karana_name_from_slot(60, "surya_siddhanta_2_67_69") == "Nāga"
    assert karana_name_from_slot(1, None) == "UNRESOLVED"


def test_tithi_domain_and_half_open_wrap():
    assert wrap_360(360.0) == 0.0
    assert wrap_360(-12.0) == 348.0
    assert tithi_label_from_index(15) == ("Śukla", "Pūrṇimā")
    assert tithi_label_from_index(30) == ("Kṛṣṇa", "Amāvāsyā")


def test_attribution_multipath_and_blocked():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    locs = load_benchmark_locations(ROOT)
    central = locs["IMD_Central_Station"]
    jd = gregorian_to_jd(2026, 3, 22.0) + 0.5

    # Multi-path diamond in Saura-paksa
    res_multi = run_compatibility_attribution(
        reg, ROOT, "TEST-MULTI", "saura_paksa_burgess_v1", "saura_paksa_rsine_midnight_v1",
        "daily_critical_instant", jd, central
    )
    assert res_multi.identifiability_status == "multiple_admissible_paths"
    assert len(res_multi.admissible_paths) == 2

    # Blocked joint/compound transition between Saura and DE440
    res_blocked = run_compatibility_attribution(
        reg, ROOT, "TEST-BLOCKED", "saura_paksa_burgess_v1", "imd_pac_variable_ayanamsa_de440_v1",
        "tithi_boundary", jd, central
    )
    assert res_blocked.identifiability_status == "joint_compound_not_identifiable"
    assert len(res_blocked.blocked_hybrids_rejected) >= 1
