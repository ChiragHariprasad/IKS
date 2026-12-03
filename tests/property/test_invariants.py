from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar import evaluate_instant_elements
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd

ROOT = Path(__file__).resolve().parents[2]
REG = ProfileRegistry(ROOT / "data" / "profiles")
SID_ENGINE = get_engine("siddhanta_exact", ROOT)
DE_ENGINE = get_engine("skyfield_de440s", ROOT)
SAURA = REG.get("saura_paksa_burgess_v1")
IMD = REG.get("imd_pac_variable_ayanamsa_de440_v1")


@settings(max_examples=25, deadline=None)
@given(day_offset=st.floats(min_value=0.0, max_value=364.9, allow_nan=False))
def test_domain_ranges_modern_and_siddhanta(day_offset: float):
    jd = gregorian_to_jd(2026, 3, 22.0) + day_offset
    for eng, prof in ((DE_ENGINE, IMD), (SID_ENGINE, SAURA)):
        el = evaluate_instant_elements(eng, prof, jd)
        assert 0.0 <= el.elongation_deg < 360.0
        assert 1 <= el.tithi_index <= 30
        assert 1 <= el.nakshatra_index <= 27
        assert 1 <= el.nakshatra_pada <= 4
        assert 1 <= el.yoga_index <= 27
        assert 1 <= el.karana_slot <= 60
