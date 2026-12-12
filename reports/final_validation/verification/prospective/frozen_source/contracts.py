"""Output contracts: the declared encoding of each printed field, checked on the output itself and not on longitudes.

A contract never guesses a convention. Every representation states its own index base, and is checked against that.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from beyond_panchanga.calendar.assignment import (
    LUNAR_MONTH_NAMES,
    NAKSHATRA_NAMES,
    VARA_NAMES,
    YOGA_NAMES,
    DailyPanchangaRecord,
    tithi_label_from_index,
)


@dataclass(frozen=True)
class OutputContract:
    name: str
    index_ranges: dict[str, tuple[int, int]]
    # Steps allowed between consecutive civil days with sunrise as critical instant, taken modulo the cycle length.
    daily_steps: dict[str, tuple[int, ...]] = field(default_factory=dict)
    counters: tuple[str, ...] = ()  # integers without a range that advance by one per day
    flags: tuple[str, ...] = ()


# Arrays of the day-level pipeline: weekday 0 = Monday (as data/golden_vectors/imd_1946_heldout.json), other indices from 1.
DAY_PIPELINE = OutputContract(
    "day_pipeline",
    {"vara": (0, 6), "tithi": (1, 30), "nakshatra": (1, 27), "yoga": (1, 27), "karana": (1, 60), "month": (1, 12)},
    {"vara": (1,), "tithi": (0, 1, 2), "nakshatra": (0, 1, 2), "yoga": (0, 1, 2), "karana": (1, 2, 3), "month": (0, 1)},
    ("kali_day",), ("adhika",))
ELEMENTS = ("tithi", "nakshatra", "yoga", "karana")


def _integer(x: Any) -> bool:
    return not isinstance(x, bool) and isinstance(x, int)


def _finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_day(rec: dict[str, Any], contract: OutputContract = DAY_PIPELINE) -> list[str]:
    """Names of the rules that one day's output breaks. `rec` holds Julian Dates and plain integers."""
    bad = []
    for name, (lo, hi) in contract.index_ranges.items():
        v = rec.get(name)
        if not _integer(v):
            bad.append(f"{name}:missing_or_not_integer")
        elif not lo <= v <= hi:
            bad.append(f"{name}:outside_{lo}..{hi}")
    bad += [f"{n}:missing_or_not_integer" for n in contract.counters if not _integer(rec.get(n))]
    bad += [f"{n}:not_boolean" for n in contract.flags if not isinstance(rec.get(n), bool)]
    bad += [f"{k}:angle_outside_0..360" for k, v in rec.get("angles", {}).items() if not _finite(v) or not 0 <= v < 360]
    rise, sset, nxt = rec.get("sunrise"), rec.get("sunset"), rec.get("next_sunrise")
    if not all(_finite(x) for x in (rise, sset, nxt)):
        return bad + ["horizon:missing_or_not_finite"]
    if not rise < sset < nxt:
        bad.append("horizon:not_in_order")
    if _finite(rec.get("civil_start")) and not rec["civil_start"] <= rise < rec["civil_start"] + 1:
        bad.append("horizon:sunrise_not_on_civil_day")
    for kind in ELEMENTS:
        ends = rec.get("ends", {}).get(kind)
        if ends is None or not all(_finite(x) for x in ends):
            bad.append(f"{kind}_end:missing_or_not_finite")
        elif any(b <= a for a, b in zip(ends, ends[1:])):
            bad.append(f"{kind}_end:not_in_order")
        elif any(not rise <= x <= nxt for x in ends):
            bad.append(f"{kind}_end:outside_panchanga_day")
    return bad


def check_transition(prev: dict[str, Any], cur: dict[str, Any], contract: OutputContract = DAY_PIPELINE) -> list[str]:
    """Names of the cyclic rules broken between two consecutive civil days. The violation belongs to `prev`."""
    bad = []
    for name, allowed in contract.daily_steps.items():
        lo, hi = contract.index_ranges[name]
        if _integer(prev.get(name)) and _integer(cur.get(name)) and (cur[name] - prev[name]) % (hi - lo + 1) not in allowed:
            bad.append(f"{name}:impossible_daily_step")
    for name in contract.counters:
        if _integer(prev.get(name)) and _integer(cur.get(name)) and cur[name] - prev[name] != 1:
            bad.append(f"{name}:not_consecutive")
    return bad


def check_daily_record(rec: DailyPanchangaRecord) -> list[str]:
    """The same idea for the public record, whose contract is names plus 1-based indices."""
    e, bad = rec.elements_at_critical_instant, []
    if rec.vara not in VARA_NAMES:
        bad.append("vara:unknown_name")
    if rec.lunar_month_name not in LUNAR_MONTH_NAMES and rec.lunar_month_status != "unresolved":
        bad.append("month:unknown_name")
    if not 1 <= e.tithi_index <= 30 or (e.paksha, e.tithi_name) != tithi_label_from_index(e.tithi_index):
        bad.append("tithi:index_and_label_disagree")
    for name, idx, label, names in (("nakshatra", e.nakshatra_index, e.nakshatra_name, NAKSHATRA_NAMES), ("yoga", e.yoga_index, e.yoga_name, YOGA_NAMES)):
        if idx is not None and not (1 <= idx <= len(names) and names[idx - 1] == label):
            bad.append(f"{name}:index_and_label_disagree")
    if e.karana_slot is not None and not (1 <= e.karana_slot <= 60 and (e.karana_slot + 1) // 2 == e.tithi_index):
        bad.append("karana:outside_tithi")
    for name in ("sun_sidereal_lon_deg", "moon_sidereal_lon_deg", "elongation_deg"):
        v = getattr(e, name)
        if not math.isfinite(v) or not 0 <= v < 360:
            bad.append(f"{name}:angle_outside_0..360")
    if rec.sunrise_jd_ut is not None and rec.sunset_jd_ut is not None and not rec.sunrise_jd_ut < rec.sunset_jd_ut:
        bad.append("horizon:not_in_order")
    for kind in ("tithi", "nakshatra", "yoga"):
        t = [ev.jd_ut for ev in getattr(rec, f"{kind}_transitions_in_day")]
        if any(b <= a for a, b in zip(t, t[1:])) or any(not rec.critical_instant_jd_ut <= x <= rec.critical_instant_jd_ut + 1.1 for x in t):
            bad.append(f"{kind}_end:not_in_order_or_outside_day")
    return bad
