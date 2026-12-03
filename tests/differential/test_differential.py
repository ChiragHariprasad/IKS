from pathlib import Path

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.events import find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd

ROOT = Path(__file__).resolve().parents[2]


def test_differential_capability_refusal_and_aligned_agreement():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    de440 = get_engine("skyfield_de440s", ROOT)
    vsop = get_engine("astronomy_engine_vsop", ROOT)
    imd_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    saura_prof = reg.get("saura_paksa_burgess_v1")

    # Misaligned execution rejected explicitly
    assert not de440.check_profile_alignment(saura_prof).is_compatible
    assert de440.check_profile_alignment(imd_prof).is_compatible

    # Aligned execution DE440s vs VSOP87 matches within 15 seconds on Tithi boundaries
    jd0 = gregorian_to_jd(2026, 3, 22.0)
    b_de = find_tithi_boundaries(de440, imd_prof, jd0, jd0 + 5.0)
    b_vs = find_tithi_boundaries(vsop, imd_prof, jd0, jd0 + 5.0)
    assert len(b_de) == len(b_vs) >= 4
    max_diff_s = max(abs(a.jd_ut - b.jd_ut) * 86400.0 for a, b in zip(b_de, b_vs))
    assert max_diff_s < 15.0
