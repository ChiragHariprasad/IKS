"""Pinned JPL DE440s ephemeris adapter built on Skyfield."""
from __future__ import annotations

from functools import lru_cache
from importlib import metadata
from pathlib import Path

from skyfield.api import Loader, wgs84
from skyfield.framelib import ecliptic_frame

from beyond_panchanga.astronomy.base import (
    BaseAstronomyEngine,
    ConfigurationAlignmentResult,
    EngineCapabilityReport,
    SolarLunarState,
)
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import Location, jd_to_datetime_utc, wrap_360


def _skyfield_version() -> str:
    try:
        return metadata.version("skyfield")
    except Exception:
        return "unknown"


@lru_cache(maxsize=4)
def _load_de440s_kernel(ephem_path_str: str):
    p = Path(ephem_path_str)
    loader = Loader(str(p.parent), verbose=False)
    eop_dir = p.parent.parent / "eop"
    if (eop_dir / "finals2000A.all").exists():
        eop_loader = Loader(str(eop_dir), verbose=False)
        ts = eop_loader.timescale(builtin=False)
    else:
        ts = loader.timescale(builtin=True)
    eph = loader(p.name)
    return ts, eph


class SkyfieldDE440Engine(BaseAstronomyEngine):
    engine_id = "skyfield_de440s"
    implementation_name = "Skyfield JPL DE440s Ephemeris Adapter"
    version = f"0.1.0 (skyfield {_skyfield_version()} + de440s.bsp)"
    license = "MIT"
    independent_of_swisseph = True

    def __init__(self, root: Path) -> None:
        self.ephem_path = root / "data" / "ephemerides" / "de440s.bsp"
        if not self.ephem_path.exists():
            raise FileNotFoundError(
                f"Missing pinned DE440s kernel at {self.ephem_path}. Run scripts/acquire_references.py first."
            )
        self.ts, self.eph = _load_de440s_kernel(str(self.ephem_path))
        self.earth = self.eph["earth"]
        self.sun = self.eph["sun"]
        self.moon = self.eph["moon"]
        self._lon_cache: dict[tuple[float, str], tuple[float, float, float, float]] = {}

    def _raw_ecliptic_lons(self, jd_val: float, scale: str = "UT") -> tuple[float, float]:
        key = (round(jd_val, 11), scale)
        cached = self._lon_cache.get(key)
        if cached is not None:
            return cached
        if scale == "TT":
            t = self.ts.tt_jd(jd_val)
        else:
            t = self.ts.from_datetime(jd_to_datetime_utc(jd_val))
        obs = self.earth.at(t)
        _, sun_trop, _ = obs.observe(self.sun).apparent().frame_latlon(ecliptic_frame)
        _, moon_trop, _ = obs.observe(self.moon).apparent().frame_latlon(ecliptic_frame)
        res = (float(wrap_360(sun_trop.degrees)), float(wrap_360(moon_trop.degrees)))
        if len(self._lon_cache) > 16384:
            self._lon_cache.clear()
        self._lon_cache[key] = res
        return res

    def capabilities(self) -> EngineCapabilityReport:
        return EngineCapabilityReport(
            engine_id=self.engine_id,
            implementation_name=self.implementation_name,
            version=self.version,
            license=self.license,
            independent_of_swisseph=True,
            supported_features=[
                "de440_numerical_ephemeris",
                "geocentric_apparent_ecliptic_of_date",
                "imd_pac_variable_ayanamsa",
                "lahiri_ayanamsa",
                "tropical_sayana",
                "topocentric_solar_altitude",
                "upper_limb_47arcmin",
                "upper_limb_50arcmin",
            ],
            unsupported_features=[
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
                    "SkyfieldDE440Engine executes modern JPL DE440s profiles and refuses classical Siddhāntic parameter bundles."
                ],
            )
        return ConfigurationAlignmentResult(
            profile_id=profile.profile_id,
            engine_id=self.engine_id,
            is_compatible=True,
            comparison_status="aligned",
            matched_fields=["sidereal", "observer", "calendar_rules"],
            unsupported_fields=[],
            unknown_fields=[],
            warnings=[],
        )

    def compute_state(self, profile: CalendarProfile, jd_ut: float, scale: str = "UT") -> SolarLunarState:
        sun_trop, moon_trop = self._raw_ecliptic_lons(jd_ut, scale=scale)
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
        dt = jd_to_datetime_utc(jd_ut)
        t = self.ts.from_datetime(dt)
        topo = self.earth + wgs84.latlon(
            location.latitude_deg, location.longitude_deg, elevation_m=location.elevation_m
        )
        alt, _, _ = topo.at(t).observe(self.sun).apparent().altaz()
        return float(alt.degrees)
