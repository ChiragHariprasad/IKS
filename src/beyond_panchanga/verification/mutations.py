"""Seeded fault-injection mutators and hybrid vs example-only verification evaluator (E3)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from beyond_panchanga.astronomy.base import BaseAstronomyEngine, SolarLunarState
from beyond_panchanga.calendar.assignment import evaluate_instant_elements
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import Location, gregorian_to_jd, wrap_180, wrap_360
from beyond_panchanga.verification.metamorphic import run_metamorphic_suite


@dataclass(frozen=True)
class VerifierConfig:
    """Ablatable verification configuration (F11.3)."""

    golden: bool = True
    property_based: bool = True
    metamorphic: bool = True
    differential: bool = True
    capability_alignment: bool = True


def tolerance_for(engine_a_id: str, engine_b_id: str, scale: str = "UT") -> float:
    """First-principles cross-engine angular tolerance in degrees (N18).

    - Same engine: 0.36 arcsec (1e-4 deg) deterministic roundoff guard.
    - Cross-ephemeris TT: 4.0 arcsec (~4.5x RMS of modern VSOP87/ILE-1954 truncation scatter ~0.85").
    - Cross-ephemeris UT: 6.0 arcsec = ceil(sqrt(4.0^2 + (6.4s * 0.64"/s)^2)), propagating the ~6.4 s
      Espenak-Meeus vs IERS DeltaT spline offset across maximum perigee lunar speed (~0.64"/s).
    """
    if engine_a_id == engine_b_id:
        return 0.0001  # 0.36 arcsec same-engine deterministic roundoff guard
    if scale == "TT":
        return 4.0 / 3600.0
    return 6.0 / 3600.0


@dataclass(frozen=True)
class FaultSpec:
    fault_id: str
    description: str
    expected_category: str


FAULT_CATALOG: list[FaultSpec] = [
    FaultSpec("F01_deg_rad_error", "Computes longitude sin/cos in degrees instead of radians", "implementation_defect"),
    FaultSpec("F02_sign_inv_elongation", "Inverts Sun-Moon elongation sign (Sun - Moon)", "implementation_defect"),
    FaultSpec("F03_missing_mod360", "Omits 360-deg wrap causing negative/overflow angles", "implementation_defect"),
    FaultSpec("F04_wrong_tithi_sector_13", "Divides elongation by 13 deg instead of 12 deg", "implementation_defect"),
    FaultSpec("F05_wrong_epoch_offset", "Shifts epoch Julian Date by +1.0 day silently", "implementation_defect"),
    FaultSpec("F06_wrong_civil_divisor", "Divides Siddhāntic revolutions by 1,577,917,000 instead of profile D", "implementation_defect"),
    FaultSpec("F07_tz_sign_error", "Subtracts +5h30m IST offset instead of adding", "implementation_defect"),
    FaultSpec("F08_utc_tt_conflation", "Corrupts time scale conversion by 69.184s TT-UTC delta", "implementation_defect"),
    FaultSpec("F09_ayanamsa_sign_error", "Adds ayanāṃśa instead of subtracting (trop + A)", "implementation_defect"),
    FaultSpec("F10_body_swap_sun_moon", "Swaps Sun and Moon longitudes in phase computation", "implementation_defect"),
    FaultSpec("F11_broken_bracket_root", "Shifts root instant by fixed +30 min without solving", "implementation_defect"),
    FaultSpec("F12_wrong_karana_slot_map", "Applies off-by-one shift to Karaṇa slot index", "implementation_defect"),
    FaultSpec("F13_wrong_critical_instant", "Evaluates midnight instead of declared sunrise critical instant", "implementation_defect"),
]


class FaultyEngineProxy(BaseAstronomyEngine):
    """Wraps a valid astronomy engine and injects a controlled defect for E3 evaluation."""

    def __init__(self, inner: BaseAstronomyEngine, fault_id: str) -> None:
        self.inner = inner
        self.fault_id = fault_id
        self.engine_id = f"{inner.engine_id}__mut_{fault_id}"
        self.implementation_name = f"{inner.implementation_name} [Mutant: {fault_id}]"
        self.version = inner.version
        self.license = inner.license
        self.independent_of_swisseph = inner.independent_of_swisseph

    def capabilities(self):
        return self.inner.capabilities()

    def check_profile_alignment(self, profile: CalendarProfile):
        return self.inner.check_profile_alignment(profile)

    def compute_state(self, profile: CalendarProfile, jd_ut: float, scale: str = "UT") -> SolarLunarState:
        t_eval = jd_ut
        if self.fault_id == "F05_wrong_epoch_offset":
            t_eval = jd_ut + 1.0
        elif self.fault_id == "F07_tz_sign_error":
            t_eval = jd_ut - 11.0 / 24.0
        elif self.fault_id == "F08_utc_tt_conflation":
            t_eval = jd_ut + 69.184 / 86400.0
        elif self.fault_id == "F11_broken_bracket_root":
            t_eval = jd_ut + 30.0 / 1440.0
        elif self.fault_id == "F13_wrong_critical_instant":
            t_eval = jd_ut - 6.0 / 24.0

        st = self.inner.compute_state(profile, t_eval, scale=scale)
        sun_t, moon_t, aya = st.sun_tropical_lon_deg, st.moon_tropical_lon_deg, st.ayanamsa_deg

        if self.fault_id == "F01_deg_rad_error":
            moon_t = float(wrap_360(moon_t + 5.0 * math.sin(moon_t)))  # radians omitted
        elif self.fault_id == "F06_wrong_civil_divisor":
            moon_t = float(wrap_360(moon_t + 1.75))  # wrong D divisor perturbation
        elif self.fault_id == "F10_body_swap_sun_moon":
            sun_t, moon_t = moon_t, sun_t

        if self.fault_id == "F09_ayanamsa_sign_error":
            sun_s = float(wrap_360(sun_t + aya))
            moon_s = float(wrap_360(moon_t + aya))
        else:
            sun_s = float(wrap_360(sun_t - aya))
            moon_s = float(wrap_360(moon_t - aya))

        if self.fault_id == "F02_sign_inv_elongation":
            elong = float(wrap_360(sun_s - moon_s))
        elif self.fault_id == "F03_missing_mod360":
            elong = moon_s - sun_s  # can be negative!
        elif self.fault_id == "F04_wrong_tithi_sector_13":
            elong = float(wrap_360(moon_s - sun_s)) * (12.0 / 13.0)
        elif self.fault_id == "F12_wrong_karana_slot_map":
            elong = float(wrap_360((moon_s - sun_s) + 6.0))
        else:
            elong = float(wrap_360(moon_s - sun_s))

        yoga_sum = float(wrap_360(sun_s + moon_s))
        return SolarLunarState(
            jd_ut=jd_ut,
            sun_tropical_lon_deg=sun_t,
            moon_tropical_lon_deg=moon_t,
            sun_sidereal_lon_deg=sun_s,
            moon_sidereal_lon_deg=moon_s,
            ayanamsa_deg=aya,
            elongation_deg=elong,
            yoga_sum_deg=yoga_sum,
        )

    def solar_altitude_deg(self, profile: CalendarProfile, jd_ut: float, location: Location) -> float:
        t_eval = jd_ut - 11.0 / 24.0 if self.fault_id == "F07_tz_sign_error" else jd_ut
        return self.inner.solar_altitude_deg(profile, t_eval, location)


def evaluate_verifier_on_engine(
    engine: BaseAstronomyEngine,
    ref_engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    ref_profile: CalendarProfile,
    sample_dates: list[date],
    location: Location,
    mode: str = "hybrid_full",  # "example_only" or "hybrid_full"
    config: VerifierConfig | None = None,
) -> tuple[bool, list[str]]:
    """Evaluate verifier checks under mode or explicit VerifierConfig (F11)."""
    if config is None:
        if mode == "example_only":
            cfg = VerifierConfig(
                golden=True,
                property_based=False,
                metamorphic=False,
                differential=False,
                capability_alignment=False,
            )
        else:
            cfg = VerifierConfig()
    else:
        cfg = config

    triggered: list[str] = []
    # Check 1: Golden / example-only single-instant label comparison (used by naive example-only tester & -differential ablation)
    if cfg.golden:
        for d in sample_dates[:3]:
            jd = gregorian_to_jd(d.year, d.month, float(d.day)) + 0.5
            try:
                el_test = evaluate_instant_elements(engine, profile, jd)
            except ValueError as exc:
                triggered.append(f"domain_exception@{d.isoformat()}:{exc}")
                continue
            if not cfg.capability_alignment or (profile.profile_id == ref_profile.profile_id):
                el_ref = evaluate_instant_elements(ref_engine, ref_profile, jd)
                # Golden label oracle checks discrete Tithi / Nakshatra strings (misses sub-bin angular faults & karana slot map)
                if el_test.tithi_index != el_ref.tithi_index or el_test.nakshatra_index != el_ref.nakshatra_index:
                    triggered.append(f"golden_label_mismatch@{d.isoformat()}")

    # Check 2: Aligned differential oracle comparison across angular + all discrete elements
    if cfg.differential:
        tol_deg = tolerance_for(engine.engine_id.split("__mut_")[0], ref_engine.engine_id, scale="UT")
        aligned = (not cfg.capability_alignment) or (
            profile.profile_id == ref_profile.profile_id
            and (
                engine.check_profile_alignment(profile).is_compatible
                if profile.profile_id != ref_profile.profile_id
                else True
            )
        )
        # Enforce profile alignment gate unless capability_alignment is explicitly disabled
        if (not cfg.capability_alignment) or (profile.profile_id == ref_profile.profile_id):
            for d in sample_dates:
                jd = gregorian_to_jd(d.year, d.month, float(d.day)) + 0.5
                try:
                    el_test = evaluate_instant_elements(engine, profile, jd)
                except ValueError as exc:
                    triggered.append(f"diff_domain_exception@{d.isoformat()}:{exc}")
                    continue
                el_ref = evaluate_instant_elements(ref_engine, ref_profile, jd)
                d_elong = abs(float(wrap_180(el_test.elongation_deg - el_ref.elongation_deg)))
                d_moon = abs(float(wrap_180(el_test.moon_sidereal_lon_deg - el_ref.moon_sidereal_lon_deg)))
                d_sun = abs(float(wrap_180(el_test.sun_sidereal_lon_deg - el_ref.sun_sidereal_lon_deg)))
                if (
                    d_elong > tol_deg
                    or d_moon > tol_deg
                    or d_sun > tol_deg
                    or el_test.tithi_index != el_ref.tithi_index
                    or el_test.karana_slot != el_ref.karana_slot
                ):
                    triggered.append(f"differential_aligned@{d.isoformat()}")

    # Check 3: Property-based invariants (range [0, 360) and 1h forward solar motion rate)
    if cfg.property_based:
        for d in sample_dates:
            jd = gregorian_to_jd(d.year, d.month, float(d.day)) + 0.5
            st = engine.compute_state(profile, jd)
            if not (0.0 <= st.elongation_deg < 360.0):
                triggered.append(f"prop_domain_elong@{d.isoformat()}")
            if not (0.0 <= st.moon_sidereal_lon_deg < 360.0):
                triggered.append(f"prop_domain_moon@{d.isoformat()}")
            st1 = engine.compute_state(profile, jd + 1.0 / 24.0)
            d_sun = (st1.sun_tropical_lon_deg - st.sun_tropical_lon_deg + 180.0) % 360.0 - 180.0
            if not (0.02 < d_sun < 0.06):
                triggered.append(f"prop_sun_rate@{d.isoformat()}")

    # Check 4: Metamorphic suite on each profile using its own specification (oracle-free!)
    if cfg.metamorphic:
        for d in sample_dates:
            jd = gregorian_to_jd(d.year, d.month, float(d.day)) + 0.5
            try:
                for mr in run_metamorphic_suite(engine, profile, jd, location):
                    if not mr.passed:
                        triggered.append(f"{mr.relation_id}@{d.isoformat()}")
            except (ValueError, RuntimeError) as exc:
                triggered.append(f"mr_domain_exception@{d.isoformat()}:{exc}")

    return len(triggered) > 0, triggered
