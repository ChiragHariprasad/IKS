from datetime import date
from pathlib import Path

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import load_benchmark_locations
from beyond_panchanga.verification import FAULT_CATALOG, FaultyEngineProxy, evaluate_verifier_on_engine

ROOT = Path(__file__).resolve().parents[2]


def test_hybrid_verifier_detects_all_13_faults_and_avoids_convention_false_positives():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    locs = load_benchmark_locations(ROOT)
    central = locs["IMD_Central_Station"]
    de440 = get_engine("skyfield_de440s", ROOT)
    imd_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    dates = [date(2026, 3, 22), date(2026, 5, 17), date(2026, 6, 15)]

    # All 13 seeded faults must be detected
    for spec in FAULT_CATALOG:
        mutant = FaultyEngineProxy(de440, spec.fault_id)
        detected, checks = evaluate_verifier_on_engine(
            mutant, de440, imd_prof, imd_prof, dates, central, mode="hybrid_full"
        )
        assert detected, f"Missed fault {spec.fault_id} ({spec.description})"

    # Legitimate convention difference (Sayana / generic 0833) must NOT be falsely flagged as defect
    sayana_prof = reg.get("modern_de440_sayana_v1")
    detected_legit, _ = evaluate_verifier_on_engine(
        de440, de440, sayana_prof, imd_prof, dates, central, mode="hybrid_full"
    )
    assert not detected_legit
