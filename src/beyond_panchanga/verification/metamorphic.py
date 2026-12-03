"""Metamorphic relation checks for oracle-free calendrical verification (Segura et al. 2016)."""
from __future__ import annotations

from dataclasses import dataclass

from beyond_panchanga.astronomy.base import BaseAstronomyEngine
from beyond_panchanga.calendar.assignment import evaluate_civil_day, evaluate_instant_elements
from beyond_panchanga.events.solver import find_local_sunrise_sunset
from beyond_panchanga.profiles.models import CalendarProfile, ProfileType
from beyond_panchanga.provenance.models import EvidenceStatus
from beyond_panchanga.time.scales import Location, wrap_180, wrap_360


@dataclass(frozen=True)
class MetamorphicResult:
    relation_id: str
    description: str
    passed: bool
    observed_delta: float
    tolerance: float
    details: str


def mr1_ayanamsa_tithi_invariance(
    engine: BaseAstronomyEngine,
    profile_a: CalendarProfile,
    profile_b_diff_ayanamsa: CalendarProfile,
    jd_ut: float,
) -> MetamorphicResult:
    """MR-1: Subtracting identical ayanamsa A from Sun and Moon leaves elongation & Tithi invariant."""
    st_a = engine.compute_state(profile_a, jd_ut)
    st_b = engine.compute_state(profile_b_diff_ayanamsa, jd_ut)
    delta_elong = abs(float(wrap_180(st_a.elongation_deg - st_b.elongation_deg)))
    el_a = evaluate_instant_elements(engine, profile_a, jd_ut)
    el_b = evaluate_instant_elements(engine, profile_b_diff_ayanamsa, jd_ut)
    passed = delta_elong < 1e-9 and (el_a.tithi_index == el_b.tithi_index)
    return MetamorphicResult(
        relation_id="MR-1",
        description="Simultaneous equal ayanamsa shift preserves Moon-Sun elongation and Tithi index",
        passed=passed,
        observed_delta=delta_elong,
        tolerance=1e-9,
        details=f"Tithi {el_a.tithi_index} vs {el_b.tithi_index}; delta_elong={delta_elong:.3e} deg",
    )


def mr2_ayanamsa_nakshatra_yoga_equivariance(
    engine: BaseAstronomyEngine,
    profile_sidereal: CalendarProfile,
    profile_tropical: CalendarProfile,
    jd_ut: float,
) -> MetamorphicResult:
    """MR-2: Changing ayanamsa by A shifts sidereal longitudes by -A and Yoga sum by -2A."""
    st_sid = engine.compute_state(profile_sidereal, jd_ut)
    st_trp = engine.compute_state(profile_tropical, jd_ut)
    a_val = st_sid.ayanamsa_deg - st_trp.ayanamsa_deg
    err_moon = abs(float(wrap_180((st_trp.moon_sidereal_lon_deg - st_sid.moon_sidereal_lon_deg) - a_val)))
    err_yoga = abs(float(wrap_180((st_trp.yoga_sum_deg - st_sid.yoga_sum_deg) - 2.0 * a_val)))
    max_err = max(err_moon, err_yoga)
    return MetamorphicResult(
        relation_id="MR-2",
        description="Ayanamsa shift A transforms lunar sidereal longitude by -A and Yoga sum by -2A",
        passed=max_err < 1e-9,
        observed_delta=max_err,
        tolerance=1e-9,
        details=f"err_moon={err_moon:.3e} deg, err_yoga={err_yoga:.3e} deg",
    )


def mr3_phase_monotonicity(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_ut: float,
    step_hours: float = 1.0,
) -> MetamorphicResult:
    """MR-3: Forward synodic phase advance delta_elong(t + dt) - delta_elong(t) > 0."""
    dt_days = step_hours / 24.0
    s0 = engine.compute_state(profile, jd_ut)
    s1 = engine.compute_state(profile, jd_ut + dt_days)
    d_phase = float(wrap_360(s1.elongation_deg - s0.elongation_deg))
    passed = 0.05 < d_phase < 2.0  # ~0.5 deg/hr
    return MetamorphicResult(
        relation_id="MR-3",
        description="Moon-Sun relative elongation increases monotonically over 1 hour",
        passed=passed,
        observed_delta=d_phase,
        tolerance=0.05,
        details=f"d_phase={d_phase:.4f} deg in {step_hours}h",
    )


def mr4_longitude_sunrise_shift(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    year: int,
    month: int,
    day: int,
    location: Location,
    delta_lon_deg: float = 5.0,
) -> MetamorphicResult:
    """MR-4: Moving observer +5 deg east advances UTC sunrise by ~20 minutes (delta_lon / 15 hours)."""
    loc_east = location.model_copy(
        update={
            "location_id": f"{location.location_id}_east5",
            "longitude_deg": location.longitude_deg + delta_lon_deg,
        }
    )
    r0, _ = find_local_sunrise_sunset(engine, profile, year, month, day, location)
    r1, _ = find_local_sunrise_sunset(engine, profile, year, month, day, loc_east)
    observed_shift_min = (r0.jd_ut - r1.jd_ut) * 1440.0
    expected_shift_min = delta_lon_deg * 4.0  # 4 minutes per degree
    err_min = abs(observed_shift_min - expected_shift_min)
    return MetamorphicResult(
        relation_id="MR-4",
        description="Eastward observer longitude shift advances local sunrise by ~4 min/deg",
        passed=err_min < 0.5,
        observed_delta=err_min,
        tolerance=0.5,
        details=f"observed={observed_shift_min:.3f}m vs expected={expected_shift_min:.3f}m",
    )


def mr5_vara_seven_day_periodicity(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    greg_date,
    location: Location,
) -> MetamorphicResult:
    """MR-5: Adding 7 civil days preserves weekday (Vara)."""
    from datetime import timedelta

    d0 = evaluate_civil_day(engine, profile, greg_date, location)
    d7 = evaluate_civil_day(engine, profile, greg_date + timedelta(days=7), location)
    passed = d0.vara == d7.vara
    return MetamorphicResult(
        relation_id="MR-5",
        description="Civil day +7 days preserves Vara weekday",
        passed=passed,
        observed_delta=0.0 if passed else 1.0,
        tolerance=0.0,
        details=f"{d0.vara} vs {d7.vara}",
    )


def run_metamorphic_suite(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_ut: float,
    location: Location,
    sayana_twin: CalendarProfile | None = None,
) -> list[MetamorphicResult]:
    from beyond_panchanga.time.scales import jd_to_datetime_utc

    dt = jd_to_datetime_utc(jd_ut)
    results = [
        mr3_phase_monotonicity(engine, profile, jd_ut),
        mr4_longitude_sunrise_shift(engine, profile, dt.year, dt.month, dt.day, location),
        mr5_vara_seven_day_periodicity(engine, profile, dt.date(), location),
    ]
    if sayana_twin is None:
        # Construct temporary synthetic tropical twin preserving astronomical model
        sayana_twin = profile.model_copy(
            update={
                "profile_id": f"{profile.profile_id}_mr_sayana",
                "profile_type": ProfileType.SYNTHETIC,
                "sidereal": profile.sidereal.model_copy(
                    update={
                        "ayanamsa_model": profile.sidereal.ayanamsa_model.model_copy(
                            update={"value": "tropical_zero", "status": EvidenceStatus.EXPERIMENTAL_ASSUMPTION}
                        ),
                        "ayanamsa_j2000_deg": profile.sidereal.ayanamsa_j2000_deg.model_copy(
                            update={"value": 0.0, "status": EvidenceStatus.EXPERIMENTAL_ASSUMPTION}
                        ),
                    }
                ),
            }
        )
    results.append(mr1_ayanamsa_tithi_invariance(engine, profile, sayana_twin, jd_ut))
    if profile.calendar_rules.yoga_span_deg.status != EvidenceStatus.UNRESOLVED:
        results.append(mr2_ayanamsa_nakshatra_yoga_equivariance(engine, profile, sayana_twin, jd_ut))
    return results
