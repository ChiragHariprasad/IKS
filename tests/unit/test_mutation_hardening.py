"""Targeted unit assertions closing AST mutation oracle and branch gaps across sidereal, assignment, and solver modules."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from beyond_panchanga.astronomy.base import (
    BaseAstronomyEngine,
    ConfigurationAlignmentResult,
    EngineCapabilityReport,
    SolarLunarState,
)
from beyond_panchanga.astronomy.siddhanta import SiddhantaExactEngine, rsine_lookup
from beyond_panchanga.calendar.assignment import (
    NAKSHATRA_NAMES,
    RASI_NAMES,
    YOGA_NAMES,
    determine_lunar_month,
    evaluate_civil_day,
    evaluate_instant_elements,
    tithi_label_from_index,
)
from beyond_panchanga.coordinates.sidereal import (
    CHITRAPAKSA_J2000_BASELINE_DEG,
    IMD_REF_AYANAMSA_DEG,
    IMD_REF_JD,
    J2000_JD,
    ayanamsa_deg,
    iau_nutation_dpsi_deg,
    lieske1977_general_precession_deg,
    sidereal_longitude,
)
from beyond_panchanga.events.solver import (
    EventRecord,
    _find_angular_crossings,
    _unwrap_step,
    find_local_sunrise_sunset,
    find_nakshatra_boundaries,
    find_yoga_boundaries,
)
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import Location, gregorian_to_jd, wrap_360

ROOT = Path(__file__).resolve().parents[2]


class _LinearMockEngine(BaseAstronomyEngine):
    """Deterministic lightweight mock engine for exact solver and calendar assertions."""

    engine_id = "mock_linear_v1"
    implementation_name = "MockLinear"
    version = "1.0"
    license = "MIT"

    def __init__(
        self,
        sun0: float = 65.0,
        moon0: float = 181.0,
        sun_rate: float = 1.0,
        moon_rate: float = 13.5,
        jd_ref: float = 2461121.5,
    ) -> None:
        self.sun0 = sun0
        self.moon0 = moon0
        self.sun_rate = sun_rate
        self.moon_rate = moon_rate
        self.jd_ref = jd_ref

    def capabilities(self) -> EngineCapabilityReport:
        return EngineCapabilityReport(
            engine_id=self.engine_id,
            implementation_name=self.implementation_name,
            version=self.version,
            license=self.license,
            independent_of_swisseph=True,
            supported_features=["mock"],
            unsupported_features=[],
            unknown_features=[],
        )

    def check_profile_alignment(self, profile) -> ConfigurationAlignmentResult:
        return ConfigurationAlignmentResult(
            profile_id=profile.profile_id,
            engine_id=self.engine_id,
            is_compatible=True,
            comparison_status="aligned",
            matched_fields=[],
            unsupported_fields=[],
            unknown_fields=[],
            warnings=[],
        )

    def compute_state(self, profile, jd_ut: float, scale: str = "UT") -> SolarLunarState:
        dt = jd_ut - self.jd_ref
        sun = wrap_360(self.sun0 + self.sun_rate * dt)
        moon = wrap_360(self.moon0 + self.moon_rate * dt)
        return SolarLunarState(
            jd_ut=jd_ut,
            sun_tropical_lon_deg=sun,
            moon_tropical_lon_deg=moon,
            sun_sidereal_lon_deg=sun,
            moon_sidereal_lon_deg=moon,
            ayanamsa_deg=0.0,
            elongation_deg=wrap_360(moon - sun),
            yoga_sum_deg=wrap_360(sun + moon),
        )

    def solar_altitude_deg(self, profile, jd_ut: float, location: Location) -> float:
        # Cosine diurnal wave peaking at 12:00 LMT and crossing -47' (~-0.7833 deg) near 06:00 and 18:00 LMT
        import math

        frac_day_lmt = (jd_ut + 0.5 + location.longitude_deg / 360.0) % 1.0
        return -0.7833333333 + 60.0 * math.sin(2.0 * math.pi * (frac_day_lmt - 0.25))


def test_sidereal_precession_nutation_and_ayanamsa_models():
    # Exact Lieske 1977 general precession across positive and negative multi-century T
    assert lieske1977_general_precession_deg(J2000_JD) == pytest.approx(0.0, abs=1e-12)
    assert lieske1977_general_precession_deg(J2000_JD + 0.25 * 36525.0) == pytest.approx(
        0.34926210986979167, abs=1e-12
    )
    assert lieske1977_general_precession_deg(J2000_JD + 1.73 * 36525.0) == pytest.approx(
        2.417684052197416, abs=1e-12
    )
    assert lieske1977_general_precession_deg(J2000_JD + 4.2 * 36525.0) == pytest.approx(
        5.872723780186667, abs=1e-12
    )
    assert lieske1977_general_precession_deg(J2000_JD - 15.0 * 36525.0) == pytest.approx(
        -20.885117916666665, abs=1e-12
    )

    # Exact 14-term IAU 1980 nutation in longitude across J2000 and multi-century T
    assert iau_nutation_dpsi_deg(J2000_JD) == pytest.approx(-0.0038656750706120464, abs=1e-12)
    assert iau_nutation_dpsi_deg(J2000_JD + 0.25 * 36525.0) == pytest.approx(4.41335770396252e-05, abs=1e-12)
    assert iau_nutation_dpsi_deg(J2000_JD + 1.73 * 36525.0) == pytest.approx(-0.0013198151523831244, abs=1e-12)
    assert iau_nutation_dpsi_deg(J2000_JD + 4.2 * 36525.0) == pytest.approx(0.004881525783650586, abs=1e-12)
    assert iau_nutation_dpsi_deg(J2000_JD - 15.0 * 36525.0) == pytest.approx(0.0018005899138701534, abs=1e-12)

    # Exercise all ayanamsa branches including TT vs UT time-scale conversion and sign of subtraction
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    imd = reg.get("imd_pac_variable_ayanamsa_de440_v1")

    p_1948 = imd.model_copy(deep=True)
    p_1948.sidereal.ayanamsa_model.value = "lahiri_imd_1948"
    a_tt = ayanamsa_deg(p_1948, IMD_REF_JD + 365.25, scale="TT")
    a_ut = ayanamsa_deg(p_1948, IMD_REF_JD + 365.25, scale="UT")
    rate = float(p_1948.sidereal.ayanamsa_rate_arcsec_per_year.value)
    assert a_tt == pytest.approx(IMD_REF_AYANAMSA_DEG + rate / 3600.0, abs=1e-12)
    assert (a_ut - a_tt) == pytest.approx((rate * (69.184 / 86400.0) / 365.25) / 3600.0, rel=1e-4)

    p_j2k = imd.model_copy(deep=True)
    p_j2k.sidereal.ayanamsa_model.value = "lahiri_j2000_linear"
    p_j2k.sidereal.ayanamsa_j2000_deg.value = CHITRAPAKSA_J2000_BASELINE_DEG
    assert ayanamsa_deg(p_j2k, J2000_JD + 730.5, scale="TT") == pytest.approx(
        CHITRAPAKSA_J2000_BASELINE_DEG + (2.0 * rate) / 3600.0, abs=1e-12
    )
    assert sidereal_longitude(100.0, p_1948, IMD_REF_JD, scale="TT") == pytest.approx(
        wrap_360(100.0 - IMD_REF_AYANAMSA_DEG), abs=1e-12
    )


def test_assignment_elements_lunar_month_and_civil_day_exact():
    # Tithi name transitions at 15, 16, 17, 29, 30
    assert tithi_label_from_index(1) == ("Śukla", "Pratipad")
    assert tithi_label_from_index(15) == ("Śukla", "Pūrṇimā")
    assert tithi_label_from_index(16) == ("Kṛṣṇa", "Pratipad")
    assert tithi_label_from_index(17) == ("Kṛṣṇa", "Dvitīyā")
    assert tithi_label_from_index(29) == ("Kṛṣṇa", "Caturdaśī")
    assert tithi_label_from_index(30) == ("Kṛṣṇa", "Amāvāsyā")

    reg = ProfileRegistry(ROOT / "data" / "profiles")
    imd = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    jd_ref = gregorian_to_jd(2026, 3, 22.0)
    eng = _LinearMockEngine(sun0=65.0, moon0=181.0, jd_ref=jd_ref)

    el = evaluate_instant_elements(eng, imd, jd_ref)
    assert el.tithi_index == 10
    assert el.nakshatra_index == 14
    assert el.nakshatra_pada == 3
    assert el.yoga_index == 19
    assert el.karana_slot == 20
    assert el.sun_rasi == RASI_NAMES[2]
    assert el.moon_rasi == RASI_NAMES[6]

    # Exercise 360/27 fallback expressions when derived span values are None
    imd_fallback = imd.model_copy(deep=True)
    imd_fallback.calendar_rules.nakshatra_span_deg.value = None
    imd_fallback.calendar_rules.yoga_span_deg.value = None
    el_fb = evaluate_instant_elements(eng, imd_fallback, jd_ref)
    assert el_fb.nakshatra_index == 14
    assert el_fb.yoga_index == 19

    # Exercise shuddha (q_j == 1) and kshaya_adjacent (q_j == 2) in determine_lunar_month
    def _ev(ev_type: str, jd_val: float, tgt_deg: float) -> EventRecord:
        return EventRecord(
            event_id=f"{ev_type}_{jd_val}",
            event_type=ev_type,
            profile_id=imd.profile_id,
            profile_version=imd.version,
            engine_id=eng.engine_id,
            location_id="IMD_Central_Station",
            jd_ut=jd_val,
            ist_iso="2026-03-22T00:00:00+05:30",
            target_deg=tgt_deg,
            bracket_a_jd=jd_val - 0.1,
            bracket_b_jd=jd_val + 0.1,
            residual_deg=0.0,
            iterations=1,
            tolerance_days=1e-9,
            derivative_deg_per_day=1.0,
        )

    conjs = [_ev("lunar_conjunction", jd_ref - 10.0, 0.0), _ev("lunar_conjunction", jd_ref + 20.0, 0.0)]
    m_shu, st_shu = determine_lunar_month(
        eng, imd, jd_ref, precomputed_conjunctions=conjs, precomputed_ingresses=[_ev("solar_ingress", jd_ref + 5.0, 90.0)]
    )
    assert (m_shu, st_shu) == ("Āṣāḍha", "shuddha")

    m_ksh, st_ksh = determine_lunar_month(
        eng,
        imd,
        jd_ref,
        precomputed_conjunctions=conjs,
        precomputed_ingresses=[_ev("solar_ingress", jd_ref + 2.0, 270.0), _ev("solar_ingress", jd_ref + 18.0, 300.0)],
    )
    assert (m_ksh, st_ksh) == ("Pauṣa", "kshaya_adjacent")

    # Exercise midnight critical instant timestamp + nakshatra boundary sector_name indexing
    loc = Location(
        location_id="Test_City",
        name="Test",
        latitude_deg=23.0,
        longitude_deg=82.5,
        utc_offset_hours=5.5,
        timezone_name="Asia/Kolkata",
    )
    mid_prof = reg.get("saura_paksa_midnight_assign_v1")
    day_rec = evaluate_civil_day(
        eng, mid_prof, date(2026, 3, 22), loc, precomputed_conjunctions=conjs, precomputed_ingresses=[_ev("solar_ingress", jd_ref + 5.0, 90.0)]
    )
    assert day_rec.critical_instant_jd_ut == pytest.approx(jd_ref - 5.5 / 24.0, abs=1e-10)
    assert day_rec.nakshatra_transitions_in_day
    first_nak = day_rec.nakshatra_transitions_in_day[0]
    assert first_nak.sector_name == NAKSHATRA_NAMES[first_nak.sector_index - 1]
    assert day_rec.yoga_transitions_in_day[0].sector_name == YOGA_NAMES[day_rec.yoga_transitions_in_day[0].sector_index - 1]


def test_solver_crossings_unwrap_and_sunrise_brackets():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    imd = reg.get("imd_pac_variable_ayanamsa_de440_v1")

    jd_ref = gregorian_to_jd(2026, 3, 22.0)

    # Unwrap across 360 -> 0 and 0 -> 360
    assert _unwrap_step(350.0, 10.0, 350.0) == pytest.approx(370.0, abs=1e-12)
    assert _unwrap_step(10.0, 350.0, 370.0) == pytest.approx(350.0, abs=1e-12)

    # Exact grid hit + wrap + nonlinear derivative (kills i>0 vs i>=0, r0*r1>0 vs >=0 and /, eps Mul/Div, base_u+180 wrap)
    evs_grid = _find_angular_crossings(
        angle_fn=lambda t: wrap_360(120.0 * (t - jd_ref)),
        jd_start=jd_ref,
        jd_end=jd_ref + 1.0,
        step_deg=30.0,
        step_days=0.25,
        event_type="tithi_boundary",
        profile=imd,
        engine_id="mock",
        location_id="loc",
    )
    assert [e.jd_ut - jd_ref for e in evs_grid] == pytest.approx([0.0, 0.25, 0.5, 0.75, 1.0], abs=1e-9)
    assert [e.sector_index for e in evs_grid] == [30, 1, 2, 3, 4]

    # Short interval < 0.5 * step_days across 360 deg with cubic acceleration
    evs_short = _find_angular_crossings(
        angle_fn=lambda t: wrap_360(355.0 + 180.0 * (t - jd_ref) + 40.0 * ((t - jd_ref) ** 3)),
        jd_start=jd_ref,
        jd_end=jd_ref + 0.08,
        step_deg=15.0,
        step_days=0.25,
        event_type="tithi_boundary",
        profile=imd,
        engine_id="mock",
        location_id="loc",
    )
    assert len(evs_short) == 1
    assert evs_short[0].target_deg == pytest.approx(0.0, abs=1e-9)
    dt_r = evs_short[0].jd_ut - jd_ref
    expected_deriv = 180.0 + 120.0 * (dt_r ** 2)
    assert evs_short[0].derivative_deg_per_day == pytest.approx(expected_deriv, abs=1e-2)

    # Fallback spans on find_nakshatra_boundaries & find_yoga_boundaries
    eng = _LinearMockEngine(sun0=65.0, moon0=181.0, jd_ref=jd_ref)
    imd_fb = imd.model_copy(deep=True)
    imd_fb.calendar_rules.nakshatra_span_deg.value = None
    imd_fb.calendar_rules.yoga_span_deg.value = None
    nak_evs = find_nakshatra_boundaries(eng, imd_fb, jd_ref, jd_ref + 1.0)
    yoga_evs = find_yoga_boundaries(eng, imd_fb, jd_ref, jd_ref + 1.0)
    assert len(nak_evs) >= 1 and nak_evs[0].sector_index == 14
    assert len(yoga_evs) >= 1 and yoga_evs[0].sector_index == 19

    # Verify fast sunrise and sunset bracket grids (0.5h spacing) and exact local LMT roots at longitude != 82.5
    delhi = Location(
        location_id="Delhi",
        name="Delhi",
        latitude_deg=28.58,
        longitude_deg=77.20,
        utc_offset_hours=5.5,
        timezone_name="Asia/Kolkata",
    )
    sr, ss = find_local_sunrise_sunset(eng, imd, 2026, 3, 22, delhi)
    assert ss is not None
    jd_0h_lmt = jd_ref - 77.20 / 360.0
    assert sr.jd_ut == pytest.approx(jd_0h_lmt + 6.0 / 24.0, abs=1e-6)
    assert ss.jd_ut == pytest.approx(jd_0h_lmt + 18.0 / 24.0, abs=1e-6)
    assert sr.bracket_b_jd - sr.bracket_a_jd == pytest.approx(0.5 / 24.0, abs=1e-6)
    assert ss.bracket_b_jd - ss.bracket_a_jd == pytest.approx(0.5 / 24.0, abs=1e-6)
    assert sr.bracket_a_jd >= jd_0h_lmt + 4.4 / 24.0
    assert ss.bracket_a_jd >= jd_0h_lmt + 16.4 / 24.0
    assert 370.0 < sr.derivative_deg_per_day < 385.0
    assert -385.0 < ss.derivative_deg_per_day < -370.0


def test_siddhanta_rsine_manda_compute_state_and_altitude():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    saura = reg.get("saura_paksa_burgess_v1")
    delhi = Location(
        location_id="Delhi",
        name="Delhi",
        latitude_deg=28.58,
        longitude_deg=77.20,
        utc_offset_hours=5.5,
        timezone_name="Asia/Kolkata",
    )
    sid = SiddhantaExactEngine()

    # Tabular Rsine interpolation between grid steps (3.75 deg) and negative quadrant
    assert rsine_lookup(5.0) == pytest.approx(299.66666666666663, abs=1e-9)
    assert rsine_lookup(192.0) == pytest.approx(-714.8000000000001, abs=1e-9)

    # Pulsating trig vs constant Rsine manda equation
    assert SiddhantaExactEngine._manda_equation_deg(
        125.0, 80.0, 14.0, 13.666666666666666, "surya_pulsating_epicycle", "continuous_trig"
    ) == pytest.approx(-1.5492164955017478, abs=1e-9)
    assert SiddhantaExactEngine._manda_equation_deg(
        125.0, 80.0, 13.5, 13.5, "aryabhata_constant_epicycle", "rsine_24_table_3438"
    ) == pytest.approx(-1.519375, abs=1e-9)

    # Full compute_state + non-zero ayanamsa check + solar altitude
    jd = gregorian_to_jd(2026, 6, 15.0) + 9.0 / 24.0
    st = sid.compute_state(saura, jd)
    assert st.sun_tropical_lon_deg == pytest.approx(59.76951832034499, abs=1e-8)
    assert st.moon_tropical_lon_deg == pytest.approx(62.718039120823434, abs=1e-8)
    assert st.elongation_deg == pytest.approx(2.948520800478441, abs=1e-8)
    assert st.yoga_sum_deg == pytest.approx(122.48755744116843, abs=1e-8)

    saura_aya = saura.model_copy(deep=True)
    saura_aya.sidereal.ayanamsa_model.value = "lahiri_imd_1948"
    saura_aya.sidereal.ayanamsa_rate_arcsec_per_year.value = 50.290966
    st_aya = sid.compute_state(saura_aya, jd)
    assert st_aya.sun_sidereal_lon_deg == pytest.approx(wrap_360(st.sun_tropical_lon_deg - st_aya.ayanamsa_deg), abs=1e-8)
    assert st_aya.moon_sidereal_lon_deg == pytest.approx(wrap_360(st.moon_tropical_lon_deg - st_aya.ayanamsa_deg), abs=1e-8)

    # Check both siddhanta_6am_lmt and non-equatorial declination solar_altitude_deg branches
    assert sid.solar_altitude_deg(saura, jd, delhi) == pytest.approx(76.15738493027688, abs=1e-9)
    saura_app = saura.model_copy(deep=True)
    saura_app.observer.sunrise_definition.value = "upper_limb_47arcmin"
    assert sid.solar_altitude_deg(saura_app, jd, delhi) == pytest.approx(59.746406526658674, abs=1e-9)

