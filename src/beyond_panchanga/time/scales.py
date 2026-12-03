"""Time scales, exact rational ahargaṇa arithmetic, Julian Day, and observer locations."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

import numpy as np
from astropy.time import Time
from pydantic import BaseModel

IST_TZ = timezone(timedelta(hours=5, minutes=30))
_J2000_DT_UTC = datetime(2000, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


class Location(BaseModel):
    location_id: str
    name: str
    latitude_deg: float
    longitude_deg: float
    elevation_m: float = 0.0
    timezone: str = "Asia/Kolkata"
    utc_offset_hours: float = 5.5
    coordinate_precision_arcmin: float = 1.0
    source: str = "manual"


def wrap_360(deg: float | np.ndarray) -> float | np.ndarray:
    res = np.mod(deg, 360.0)
    if isinstance(deg, (int, float, np.floating)):
        val = float(res)
        return 0.0 if val >= 360.0 - 1e-13 else val
    return res


def wrap_180(deg: float | np.ndarray) -> float | np.ndarray:
    return (np.mod(deg + 180.0, 360.0)) - 180.0


def julian_calendar_to_jd(year: int, month: int, day: float) -> float:
    """Proleptic Julian calendar (astronomical year numbering: 3102 BCE = -3101) to JD."""
    y, m = year, month
    if m <= 2:
        y -= 1
        m += 12
    return float(int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + day - 1524.5)


def gregorian_to_jd(year: int, month: int, day: float) -> float:
    """Proleptic Gregorian calendar to JD."""
    y, m = year, month
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return float(int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + day + b - 1524.5)


def datetime_to_jd_ut(dt: datetime) -> float:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    day_frac = (
        dt_utc.day
        + (dt_utc.hour + (dt_utc.minute + (dt_utc.second + dt_utc.microsecond / 1e6) / 60.0) / 60.0) / 24.0
    )
    return gregorian_to_jd(dt_utc.year, dt_utc.month, day_frac)


def jd_to_datetime_utc(jd: float) -> datetime:
    if jd >= 2299160.5:
        return _J2000_DT_UTC + timedelta(days=jd - 2451545.0)
    t = Time(jd, format="jd", scale="utc")
    return t.to_datetime(timezone.utc)


def jd_to_ist_iso(jd: float) -> str:
    return jd_to_datetime_utc(jd).astimezone(IST_TZ).isoformat()


def utc_to_tt_jd(jd_utc: float) -> float:
    t = Time(jd_utc, format="jd", scale="utc")
    return float(t.tt.jd)


def ahargana_fraction(jd_ut: float | Fraction, jd_epoch: float | Fraction) -> Fraction:
    """Compute elapsed days (ahargaṇa) from profile epoch using exact Fraction arithmetic."""
    t_num = jd_ut if isinstance(jd_ut, Fraction) else Fraction(jd_ut).limit_denominator(10**9)
    e_num = jd_epoch if isinstance(jd_epoch, Fraction) else Fraction(jd_epoch).limit_denominator(10**9)
    return t_num - e_num


def load_benchmark_locations(root: Path) -> dict[str, Location]:
    manifest_path = root / "data" / "benchmark" / "manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {item["location_id"]: Location.model_validate(item) for item in data["locations"]}
