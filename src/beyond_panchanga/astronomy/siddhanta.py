"""Exact classical Siddhāntic astronomy engine (rational ahargaṇa + primary epicycle/Rsine rules)."""
from __future__ import annotations

import math
from fractions import Fraction

from beyond_panchanga.astronomy.base import (
    BaseAstronomyEngine,
    ConfigurationAlignmentResult,
    EngineCapabilityReport,
    SolarLunarState,
)
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import Location, ahargana_fraction, wrap_360

# Surya-Siddhanta 2.15-22 standard 24-entry Rsine table (R = 3438', step = 225' = 3.75 deg)
SURYA_RSINE_R = 3438.0
SURYA_RSINE_STEP_DEG = 3.75
SURYA_RSINE_TABLE: tuple[float, ...] = (
    0.0,
    225.0, 449.0, 671.0, 890.0, 1105.0, 1315.0,
    1520.0, 1719.0, 1910.0, 2093.0, 2267.0, 2431.0,
    2585.0, 2728.0, 2859.0, 2978.0, 3084.0, 3177.0,
    3256.0, 3321.0, 3372.0, 3409.0, 3431.0, 3438.0,
)


def rsine_lookup(angle_deg: float) -> float:
    """Classical SS 2.15-22 tabular Rsine in [-3438, +3438] via piecewise linear interpolation."""
    a = float(wrap_360(angle_deg))
    sign = 1.0
    if a > 180.0:
        a = 360.0 - a
        sign = -1.0
    if a > 90.0:
        a = 180.0 - a
    pos = a / SURYA_RSINE_STEP_DEG
    idx = min(int(math.floor(pos)), 23)
    frac = pos - idx
    val = SURYA_RSINE_TABLE[idx] + frac * (SURYA_RSINE_TABLE[idx + 1] - SURYA_RSINE_TABLE[idx])
    return sign * val


def inv_rsine_deg(rsine_val: float) -> float:
    """Inverse tabular Rsine (arc in degrees in [-90, 90])."""
    sign = 1.0 if rsine_val >= 0.0 else -1.0
    v = min(abs(rsine_val), SURYA_RSINE_R)
    for idx in range(24):
        lo, hi = SURYA_RSINE_TABLE[idx], SURYA_RSINE_TABLE[idx + 1]
        if v <= hi or idx == 23:
            frac = 0.0 if hi == lo else (v - lo) / (hi - lo)
            return sign * (idx + frac) * SURYA_RSINE_STEP_DEG
    return sign * 90.0


class SiddhantaExactEngine(BaseAstronomyEngine):
    engine_id = "siddhanta_exact"
    implementation_name = "Beyond Panchanga Classical Siddhānta Engine"
    version = "0.1.0"
    license = "MIT"
    independent_of_swisseph = True

    def capabilities(self) -> EngineCapabilityReport:
        return EngineCapabilityReport(
            engine_id=self.engine_id,
            implementation_name=self.implementation_name,
            version=self.version,
            license=self.license,
            independent_of_swisseph=True,
            supported_features=[
                "classical_yuga_ahargana_fraction",
                "aryabhata_constant_epicycle",
                "surya_pulsating_epicycle",
                "mean_motion_only",
                "rsine_24_table_3438",
                "continuous_trig",
                "siddhanta_6am_lmt_sunrise",
            ],
            unsupported_features=[
                "de440_numerical_ephemeris",
                "topocentric_atmospheric_refraction_sunrise",
            ],
            unknown_features=[],
        )

    def check_profile_alignment(self, profile: CalendarProfile) -> ConfigurationAlignmentResult:
        matched: list[str] = []
        unsupported: list[str] = []
        warnings: list[str] = []
        if profile.epoch is None or profile.constants is None or profile.manda is None:
            unsupported.extend(["epoch", "constants", "manda"])
            return ConfigurationAlignmentResult(
                profile_id=profile.profile_id,
                engine_id=self.engine_id,
                is_compatible=False,
                comparison_status="not_comparable",
                matched_fields=matched,
                unsupported_fields=unsupported,
                unknown_fields=[],
                warnings=["SiddhantaExactEngine requires historical epoch, constants, and manda sections."],
            )
        matched.extend(["epoch", "constants", "manda", "sidereal", "calendar_rules"])
        if profile.observer.sunrise_definition.value != "siddhanta_6am_lmt":
            unsupported.append("observer.sunrise_definition")
            warnings.append(
                f"Engine models mean siddhantic sunrise; '{profile.observer.sunrise_definition.value}' is approximate."
            )
        else:
            matched.append("observer.sunrise_definition")
        comp_status = "partially_aligned" if unsupported else "aligned"
        return ConfigurationAlignmentResult(
            profile_id=profile.profile_id,
            engine_id=self.engine_id,
            is_compatible=True,
            comparison_status=comp_status,
            matched_fields=matched,
            unsupported_fields=unsupported,
            unknown_fields=[],
            warnings=warnings,
        )

    @staticmethod
    def _mean_lon_deg(
        init_deg: float, revs: int, civil_days: int, elapsed_days: Fraction
    ) -> float:
        # Exact rational revolution fraction before float reduction avoids 5,000-yr drift
        rev_frac = Fraction(revs, civil_days) * elapsed_days
        frac_turn = rev_frac - math.floor(rev_frac)
        return float(wrap_360(init_deg + float(frac_turn) * 360.0))

    @staticmethod
    def _manda_equation_deg(
        mean_lon: float,
        apogee_lon: float,
        epi_even: float,
        epi_odd: float,
        formula_type: str,
        sine_method: str,
    ) -> float:
        if formula_type == "mean_motion_only":
            return 0.0
        anomaly_deg = float(wrap_360(mean_lon - apogee_lon))
        if sine_method == "rsine_24_table_3438":
            sin_a = rsine_lookup(anomaly_deg) / SURYA_RSINE_R
        else:
            sin_a = math.sin(math.radians(anomaly_deg))

        if formula_type == "surya_pulsating_epicycle":
            # SS 2.38: E = E_even - (E_even - E_odd) * |sin(anomaly)|
            epicycle = epi_even - (epi_even - epi_odd) * abs(sin_a)
        elif formula_type == "aryabhata_constant_epicycle":
            epicycle = epi_even
        else:
            raise ValueError(f"Unsupported manda correction_formula_type: {formula_type}")

        arg = (epicycle / 360.0) * sin_a
        if sine_method == "rsine_24_table_3438":
            return -inv_rsine_deg(arg * SURYA_RSINE_R)
        return -math.degrees(math.asin(max(-1.0, min(1.0, arg))))

    def compute_state(self, profile: CalendarProfile, jd_ut: float, scale: str = "UT") -> SolarLunarState:
        if scale != "UT":
            raise ValueError(f"SiddhantaExactEngine only supports classical UT scale, got {scale!r}.")
        if profile.epoch is None or profile.constants is None or profile.manda is None:
            raise ValueError(f"Profile {profile.profile_id} lacks classical Siddhānta sections.")

        ep = profile.epoch
        co = profile.constants
        ma = profile.manda
        d_civ = int(co.civil_days_in_period.value)
        elapsed = ahargana_fraction(jd_ut, float(ep.julian_date_epoch.value))

        mean_sun = self._mean_lon_deg(
            float(ep.initial_sun_deg.value), int(co.sun_revolutions.value), d_civ, elapsed
        )
        mean_moon = self._mean_lon_deg(
            float(ep.initial_moon_deg.value), int(co.moon_revolutions.value), d_civ, elapsed
        )
        moon_apogee = self._mean_lon_deg(
            float(ep.initial_moon_apogee_deg.value),
            int(co.moon_apogee_revolutions.value),
            d_civ,
            elapsed,
        )
        sun_apogee_kalpa_revs = int(ma.sun_apogee_rev_per_kalpa.value or 0)
        sun_apogee = self._mean_lon_deg(
            float(ma.sun_apogee_deg.value), sun_apogee_kalpa_revs, 1000 * d_civ, elapsed
        )

        ftype = str(ma.correction_formula_type.value)
        smethod = str(ma.sine_method.value)
        corr_sun = self._manda_equation_deg(
            mean_sun,
            sun_apogee,
            float(ma.sun_epicycle_even_deg.value),
            float(ma.sun_epicycle_odd_deg.value),
            ftype,
            smethod,
        )
        corr_moon = self._manda_equation_deg(
            mean_moon,
            moon_apogee,
            float(ma.moon_epicycle_even_deg.value),
            float(ma.moon_epicycle_odd_deg.value),
            ftype,
            smethod,
        )

        true_sun = float(wrap_360(mean_sun + corr_sun))
        true_moon = float(wrap_360(mean_moon + corr_moon))
        aya = ayanamsa_deg(profile, jd_ut)
        sun_sid = float(wrap_360(true_sun - aya))
        moon_sid = float(wrap_360(true_moon - aya))
        elong = float(wrap_360(moon_sid - sun_sid))
        yoga_sum = float(wrap_360(sun_sid + moon_sid))
        return SolarLunarState(
            jd_ut=jd_ut,
            sun_tropical_lon_deg=true_sun,
            moon_tropical_lon_deg=true_moon,
            sun_sidereal_lon_deg=sun_sid,
            moon_sidereal_lon_deg=moon_sid,
            ayanamsa_deg=aya,
            elongation_deg=elong,
            yoga_sum_deg=yoga_sum,
        )

    def solar_altitude_deg(
        self, profile: CalendarProfile, jd_ut: float, location: Location
    ) -> float:
        """Mean Siddhāntic hour-angle solar altitude (0° at 06:00 and 18:00 LMT)."""
        lmt_hours = ((jd_ut + 0.5) * 24.0 + location.longitude_deg / 15.0) % 24.0
        hour_angle_deg = (lmt_hours - 12.0) * 15.0
        # Include simple Siddhāntic declination (24° obliquity) if observer asks for apparent sunrise, else pure equatorial 06:00 LMT
        if profile.observer.sunrise_definition.value == "siddhanta_6am_lmt":
            return 90.0 * math.cos(math.radians(hour_angle_deg))
        st = self.compute_state(profile, jd_ut)
        decl_rad = math.asin(math.sin(math.radians(24.0)) * math.sin(math.radians(st.sun_tropical_lon_deg)))
        lat_rad = math.radians(location.latitude_deg)
        sin_alt = math.sin(lat_rad) * math.sin(decl_rad) + math.cos(lat_rad) * math.cos(decl_rad) * math.cos(math.radians(hour_angle_deg))
        return math.degrees(math.asin(max(-1.0, min(1.0, sin_alt))))
