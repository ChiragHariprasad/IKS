from pathlib import Path

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations
from beyond_panchanga.verification import run_metamorphic_suite

ROOT = Path(__file__).resolve().parents[2]


def test_metamorphic_relations_hold_across_profiles():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    locs = load_benchmark_locations(ROOT)
    central = locs["IMD_Central_Station"]
    jd = gregorian_to_jd(2026, 5, 17.0) + 0.25

    for prof_id in ("imd_pac_variable_ayanamsa_de440_v1", "saura_paksa_burgess_v1", "arya_paksa_commentary_v1"):
        prof = reg.get(prof_id)
        eng = get_engine(prof.default_engine, ROOT)
        results = run_metamorphic_suite(eng, prof, jd, central)
        assert all(r.passed for r in results), f"Failed MR in {prof_id}: {[r for r in results if not r.passed]}"
