"""Sidereal reference (ayanāṃśa) and coordinate transformations."""
from __future__ import annotations

import math

import erfa

from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import utc_to_tt_jd, wrap_360

# J2000.0 epoch: JD 2451545.0 TT (2000-01-01 12:00 TT)
J2000_JD = 2451545.0
# IMD PAC Rashtriya Panchang 1948 SE anchor: 1 Chaitra 1948 SE (2026-03-22 00:00 TT = JD 2461121.5 TT)
# Printed True Ayanamsa = 24° 13' 30'' (p. 22), Mean Ayanamsa = 24° 13' 24'' (p. 167)
IMD_REF_JD = 2461121.5
IMD_REF_AYANAMSA_DEG = 24.0 + 13.0 / 60.0 + 30.0 / 3600.0  # 24.225 deg (A_true(t_0))
CHITRAPAKSA_J2000_BASELINE_DEG = 23.0 + 51.0 / 60.0 + 25.53 / 3600.0  # 23.8570916667 deg


def lieske1977_general_precession_deg(jd_tt: float) -> float:
    """General precession in longitude p_A(T) under IAU 1976 (Lieske et al. 1977, eq. 5) in degrees."""
    T = (jd_tt - J2000_JD) / 36525.0
    p_arcsec = (5029.0966 * T) + (1.11113 * T * T) - (0.000006 * T * T * T)
    return p_arcsec / 3600.0


def iau_nutation_dpsi_deg(jd_tt: float) -> float:
    """Truncated 14-term 1980 IAU Theory of Nutation in longitude (Seidelmann 1982; Meeus Ch. 22) in degrees.

    Coefficients are in units of 0.0001 arcseconds; fundamental arguments (D, M, M', F, Omega)
    follow IAU 1976/1980 polynomial expressions in Julian centuries TT from J2000.0.
    Verified across 365 daily 00:00 TT epochs (2026-03-22..2027-03-21) against Skyfield IAU 2000B:
    min=0.00003", MAE=0.0108", p95=0.0241", max=0.0299" (< 0.030").
    """
    T = (jd_tt - J2000_JD) / 36525.0
    D = math.radians((297.85036 + 445267.111480 * T - 0.0019142 * T * T) % 360.0)
    M = math.radians((357.52772 + 35999.050340 * T - 0.0001603 * T * T) % 360.0)
    Mp = math.radians((134.96298 + 477198.867398 * T + 0.0086972 * T * T) % 360.0)
    F = math.radians((93.27191 + 483202.017538 * T - 0.0036825 * T * T) % 360.0)
    Om = math.radians((125.04452 - 1934.136261 * T + 0.0020708 * T * T) % 360.0)
    terms = (
        (0, 0, 0, 0, 1, -171996.0, -174.2),
        (-2, 0, 0, 2, 2, -13187.0, -1.6),
        (0, 0, 0, 2, 2, -2274.0, -0.2),
        (0, 0, 0, 0, 2, 2062.0, 0.2),
        (0, 1, 0, 0, 0, 1426.0, -3.4),
        (0, 0, 1, 0, 0, 712.0, 0.1),
        (-2, 1, 0, 2, 2, -517.0, 1.2),
        (0, 0, 0, 2, 1, -386.0, -0.4),
        (0, 0, 1, 2, 2, -301.0, 0.0),
        (-2, -1, 0, 2, 2, 217.0, -0.5),
        (-2, 0, 1, 0, 0, -158.0, 0.0),
        (-2, 0, 0, 2, 1, 129.0, 0.1),
        (0, 0, -1, 2, 2, 123.0, 0.0),
        (2, 0, 0, 0, 0, 63.0, 0.0),
    )
    dpsi_0001_as = 0.0
    for cD, cM, cMp, cF, cOm, a, b in terms:
        arg = cD * D + cM * M + cMp * Mp + cF * F + cOm * Om
        dpsi_0001_as += (a + b * T) * math.sin(arg)
    return (dpsi_0001_as * 1e-4) / 3600.0


_P_IMD_REF_DEG = lieske1977_general_precession_deg(IMD_REF_JD)
_DPSI_IMD_REF_DEG = iau_nutation_dpsi_deg(IMD_REF_JD)


def iau2006_2000a_true_precession_deg(jd_tt: float) -> float:
    """IAU 2006 general precession plus IAU 2000A (P03-adjusted) nutation in longitude, in degrees."""
    d = jd_tt - 2400000.5
    return math.degrees(erfa.p06e(2400000.5, d)[12] + erfa.nut06a(2400000.5, d)[0])


_P_DPSI_2006_IMD_REF_DEG = iau2006_2000a_true_precession_deg(IMD_REF_JD)


def ayanamsa_deg(profile: CalendarProfile, jd_val: float, scale: str = "UT") -> float:
    """Return profile-defined sidereal offset A_p(t) relative to the true equinox of date."""
    model = profile.sidereal.ayanamsa_model.value
    if model in ("siddhantic_zero", "tropical_zero"):
        return 0.0
    # The engine treats UT input as UTC; leap seconds vary with the epoch.
    jd_tt = jd_val if scale == "TT" else utc_to_tt_jd(jd_val)
    rate = float(profile.sidereal.ayanamsa_rate_arcsec_per_year.value or 50.290966)
    if model == "lahiri_imd_1948":
        years_since_imd = (jd_tt - IMD_REF_JD) / 365.25
        return IMD_REF_AYANAMSA_DEG + (rate * years_since_imd) / 3600.0
    if model in ("imd_pac_variable_ayanamsa", "true_chitrapaksa_j2000"):
        # Anchored variable form:
        # A_true(t) = A_true(t_0) + [P_Lieske77(t) - P_Lieske77(t_0)] + [dpsi_IAU80(t) - dpsi_IAU80(t_0)]
        # where t_0 = JD 2461121.5 TT (2026-03-22 00:00 TT) and A_true(t_0) = 24°13'30''
        delta_p = lieske1977_general_precession_deg(jd_tt) - _P_IMD_REF_DEG
        delta_nut = iau_nutation_dpsi_deg(jd_tt) - _DPSI_IMD_REF_DEG
        return IMD_REF_AYANAMSA_DEG + delta_p + delta_nut
    if model == "iau2006_2000a_anchored":
        # Same anchor, but the precession-nutation model that Skyfield applies to the longitudes.
        return IMD_REF_AYANAMSA_DEG + iau2006_2000a_true_precession_deg(jd_tt) - _P_DPSI_2006_IMD_REF_DEG
    if model == "lahiri_j2000_linear":
        base = float(profile.sidereal.ayanamsa_j2000_deg.value or CHITRAPAKSA_J2000_BASELINE_DEG)
        years_since_j2000 = (jd_tt - J2000_JD) / 365.25
        return base + (rate * years_since_j2000) / 3600.0
    raise ValueError(f"Unknown ayanamsa_model: {model}")


def sidereal_longitude(
    tropical_lon_deg: float, profile: CalendarProfile, jd_val: float, scale: str = "UT"
) -> float:
    return float(wrap_360(tropical_lon_deg - ayanamsa_deg(profile, jd_val, scale=scale)))
