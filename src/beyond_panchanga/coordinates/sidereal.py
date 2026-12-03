"""Sidereal reference (ayanāṃśa) and coordinate transformations."""
from __future__ import annotations

from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import wrap_360

# J2000.0 JD = 2451545.0 TT (~2000-01-01 12:00 TT)
J2000_JD = 2451545.0
# IMD 1 Chaitra 1948 SE (2026-03-22 00:00 UT = JD 2461121.5): 24° 13' 30'' = 24.225 deg
IMD_REF_JD = 2461121.5
IMD_REF_AYANAMSA_DEG = 24.0 + 13.0 / 60.0 + 30.0 / 3600.0  # 24.225 deg


def ayanamsa_deg(profile: CalendarProfile, jd_ut: float) -> float:
    """Return profile-defined sidereal offset A_p(t) in degrees."""
    model = profile.sidereal.ayanamsa_model.value
    if model in ("siddhantic_zero", "tropical_zero"):
        return 0.0
    rate = float(profile.sidereal.ayanamsa_rate_arcsec_per_year.value or 50.290966)
    if model == "lahiri_imd_1948":
        years_since_imd = (jd_ut - IMD_REF_JD) / 365.25
        return IMD_REF_AYANAMSA_DEG + (rate * years_since_imd) / 3600.0
    if model == "lahiri_j2000_linear":
        base = float(profile.sidereal.ayanamsa_j2000_deg.value or 23.85709)
        years_since_j2000 = (jd_ut - J2000_JD) / 365.25
        return base + (rate * years_since_j2000) / 3600.0
    raise ValueError(f"Unknown ayanamsa_model: {model}")


def sidereal_longitude(tropical_lon_deg: float, profile: CalendarProfile, jd_ut: float) -> float:
    return float(wrap_360(tropical_lon_deg - ayanamsa_deg(profile, jd_ut)))
