"""Independent modern analytical ephemeris engine via astronomy-engine (MIT: VSOP87 / ILE 1954 / NOVAS C 3.1)."""
from __future__ import annotations

from importlib import metadata

import astronomy

from beyond_panchanga.astronomy.base import (
    BaseAstronomyEngine,
    ConfigurationAlignmentResult,
    EngineCapabilityReport,
    SolarLunarState,
)
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import Location, jd_to_datetime_utc, wrap_360


def _ae_version() -> str:
    try:
        return metadata.version("astronomy-engine")
    except Exception:
        return "2.1.19"


class AstronomyEngineAdapter(BaseAstronomyEngine):
    engine_id = "astronomy_engine_vsop"
    implementation_name = "Astronomy Engine (VSOP87 Sun / ILE-1954 Brown Moon / NOVAS C 3.1)"
    version = f"0.1.0 (astronomy-engine {_ae_version()})"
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
                "geocentric_apparent_ecliptic_of_date",
                "vsop87_earth_sun_novas_c31",
                "ile1954_brown_moon_montenbruck",
                "imd_pac_variable_ayanamsa",
                "lahiri_ayanamsa",
                "tropical_sayana",
                "topocentric_solar_altitude",
                "upper_limb_47arcmin",
                "upper_limb_50arcmin",
            ],
            unsupported_features=[
                "de440_numerical_ephemeris",
                "elp2000_lunar_theory",
                "classical_yuga_ahargana",
                "siddhanta_manda_epicycles",
            ],
            unknown_features=[],
        )

    def check_profile_alignment(self, profile: CalendarProfile) -> ConfigurationAlignmentResult:
        if profile.epoch is not None or profile.constants is not None:
            return ConfigurationAlignmentResult(
                profile_id=profile.profile_id,
                engine_id=self.engine_id,
                is_compatible=False,
                comparison_status="not_comparable",
                matched_fields=[],
                unsupported_fields=["epoch", "constants", "manda"],
                unknown_fields=[],
                warnings=[
                    "AstronomyEngineAdapter executes modern apparent ecliptic profiles and cannot execute Siddhāntic bundles."
                ],
            )
        return ConfigurationAlignmentResult(
            profile_id=profile.profile_id,
            engine_id=self.engine_id,
            is_compatible=True,
            comparison_status="partially_aligned",
            matched_fields=["sidereal", "observer", "calendar_rules"],
            unsupported_fields=["de440_numerical_ephemeris"],
            unknown_fields=[],
            warnings=[
                "Uses VSOP87 Sun, NOVAS C 3.1/IAU2000B frames, and NAO Improved Lunar Ephemeris 1954 (E. W. Brown / Montenbruck & Pfleger Moon), nominally ~±1' long-span, rather than JPL DE440s SPK."
            ],
        )

    def __init__(self) -> None:
        self._lon_cache: dict[tuple[float, str], tuple[float, float]] = {}

    @staticmethod
    def _astro_time(jd_val: float, scale: str = "UT") -> astronomy.Time:
        if scale == "TT":
            return astronomy.Time.FromTerrestrialTime(jd_val - 2451545.0)
        dt = jd_to_datetime_utc(jd_val)
        sec = dt.second + dt.microsecond / 1_000_000.0
        return astronomy.Time.Make(dt.year, dt.month, dt.day, dt.hour, dt.minute, sec)

    def compute_state(self, profile: CalendarProfile, jd_ut: float, scale: str = "UT") -> SolarLunarState:
        key = (round(jd_ut, 11), scale)
        cached = self._lon_cache.get(key)
        if cached is None:
            t = self._astro_time(jd_ut, scale=scale)
            sun_trop = float(wrap_360(astronomy.SunPosition(t).elon))
            moon_trop = float(wrap_360(astronomy.EclipticGeoMoon(t).lon))
            if len(self._lon_cache) > 16384:
                self._lon_cache.clear()
            self._lon_cache[key] = (sun_trop, moon_trop)
        else:
            sun_trop, moon_trop = cached

        aya = ayanamsa_deg(profile, jd_ut, scale=scale)
        sun_sid = float(wrap_360(sun_trop - aya))
        moon_sid = float(wrap_360(moon_trop - aya))
        elong = float(wrap_360(moon_sid - sun_sid))
        yoga_sum = float(wrap_360(sun_sid + moon_sid))
        return SolarLunarState(
            jd_ut=jd_ut,
            sun_tropical_lon_deg=sun_trop,
            moon_tropical_lon_deg=moon_trop,
            sun_sidereal_lon_deg=sun_sid,
            moon_sidereal_lon_deg=moon_sid,
            ayanamsa_deg=aya,
            elongation_deg=elong,
            yoga_sum_deg=yoga_sum,
        )

    def solar_altitude_deg(
        self, profile: CalendarProfile, jd_ut: float, location: Location
    ) -> float:
        t = self._astro_time(jd_ut)
        obs = astronomy.Observer(location.latitude_deg, location.longitude_deg, location.elevation_m)
        eq = astronomy.Equator(astronomy.Body.Sun, t, obs, True, True)
        hor = astronomy.Horizon(t, obs, eq.ra, eq.dec, astronomy.Refraction.Airless)
        return float(hor.altitude)
