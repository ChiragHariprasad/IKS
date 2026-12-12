"""Astronomical event solver layer: unwrapped phase tracking, bracketed Brent roots, and sunrise/ingress solvers."""
from __future__ import annotations

import math
from typing import Callable, Literal

import numpy as np
from pydantic import BaseModel
from scipy.optimize import brentq

from beyond_panchanga.astronomy.base import BaseAstronomyEngine
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.provenance.models import EvidenceStatus
from beyond_panchanga.time.scales import Location, gregorian_to_jd, jd_to_ist_iso, wrap_360

EventType = Literal[
    "tithi_boundary",
    "lunar_conjunction",
    "lunar_opposition",
    "solar_ingress",
    "nakshatra_boundary",
    "yoga_boundary",
    "local_sunrise",
    "local_sunset",
]


class EventRecord(BaseModel):
    event_id: str
    event_type: EventType
    profile_id: str
    profile_version: str
    engine_id: str
    location_id: str
    jd_ut: float
    ist_iso: str
    target_deg: float
    sector_index: int | None = None
    sector_name: str | None = None
    bracket_a_jd: float
    bracket_b_jd: float
    residual_deg: float
    iterations: int
    tolerance_days: float
    derivative_deg_per_day: float
    solver_name: str = "scipy.optimize.brentq"
    source_rule_id: str = ""
    evidence_ids: list[str] = []


def _unwrap_step(prev_val: float, next_wrapped: float, prev_unwrapped: float) -> float:
    delta = (next_wrapped - (prev_val % 360.0) + 180.0) % 360.0 - 180.0
    return prev_unwrapped + delta


def _bracketed_solve(
    fn: Callable[[float], float],
    a: float,
    b: float,
    xtol_days: float = 1e-9,  # ~0.086 milliseconds
) -> tuple[float, float, int]:
    fa = fn(a)
    fb = fn(b)
    if fa == 0.0:
        return a, 0.0, 0
    if fb == 0.0:
        return b, 0.0, 0
    # Solve for days since `a`: brentq's rtol scales with the root, and rtol * JD would be ~20 ms.
    offset, res = brentq(lambda dt: fn(a + dt), 0.0, b - a, xtol=xtol_days, rtol=1e-13, maxiter=100, full_output=True)
    root = a + float(offset)
    return root, float(fn(root)), int(res.iterations)


def _find_angular_crossings(
    angle_fn: Callable[[float], float],
    jd_start: float,
    jd_end: float,
    step_deg: float,
    step_days: float,
    event_type: EventType,
    profile: CalendarProfile,
    engine_id: str,
    location_id: str,
    xtol_days: float = 1e-9,
    source_rule_id: str = "",
    evidence_ids: list[str] | None = None,
    sector_count: int = 30,
) -> list[EventRecord]:
    grid = np.arange(jd_start, jd_end + step_days * 0.5, step_days)
    if grid[-1] < jd_end:
        grid = np.append(grid, jd_end)

    wrapped = [float(wrap_360(angle_fn(float(t)))) for t in grid]
    unwrapped = [wrapped[0]]
    for i in range(1, len(wrapped)):
        unwrapped.append(_unwrap_step(wrapped[i - 1], wrapped[i], unwrapped[-1]))

    events: list[EventRecord] = []
    ev_ids = evidence_ids or []
    for i in range(len(grid) - 1):
        u0, u1 = unwrapped[i], unwrapped[i + 1]
        t0, t1 = float(grid[i]), float(grid[i + 1])
        lo_k = math.floor(min(u0, u1) / step_deg)
        hi_k = math.floor(max(u0, u1) / step_deg)
        # Check crossings of k * step_deg in (t0, t1]
        for k in range(lo_k, hi_k + 1):
            target_unwrapped = k * step_deg
            if not ((u0 <= target_unwrapped <= u1) or (u1 <= target_unwrapped <= u0)):
                continue
            if abs(u0 - target_unwrapped) < 1e-12 and i > 0:
                continue  # already recorded on previous bracket right endpoint
            # Define continuous local residual centered around u0
            base_k_deg = float(wrap_360(target_unwrapped))

            def residual(t: float, base_u: float = u0, t_ref: float = t0, tgt: float = target_unwrapped) -> float:
                # Local unwrapped difference relative to u0
                ang = float(wrap_360(angle_fn(t)))
                diff = (ang - (base_u % 360.0) + 180.0) % 360.0 - 180.0
                return (base_u + diff) - tgt

            r0 = residual(t0)
            r1 = residual(t1)
            if r0 * r1 > 0:
                continue
            root_jd, res_val, iters = _bracketed_solve(residual, t0, t1, xtol_days=xtol_days)
            eps = 1.0 / 1440.0  # 1 minute finite difference for derivative
            deriv = (residual(root_jd + eps) - residual(root_jd - eps)) / (2.0 * eps)
            sector_idx = ((k - 1) % sector_count) + 1
            events.append(
                EventRecord(
                    event_id=f"{event_type}_{profile.profile_id}_{root_jd:.6f}",
                    event_type=event_type,
                    profile_id=profile.profile_id,
                    profile_version=profile.version,
                    engine_id=engine_id,
                    location_id=location_id,
                    jd_ut=root_jd,
                    ist_iso=jd_to_ist_iso(root_jd),
                    target_deg=base_k_deg,
                    sector_index=sector_idx,
                    bracket_a_jd=t0,
                    bracket_b_jd=t1,
                    residual_deg=abs(res_val),
                    iterations=iters,
                    tolerance_days=xtol_days,
                    derivative_deg_per_day=deriv,
                    source_rule_id=source_rule_id,
                    evidence_ids=ev_ids,
                )
            )
    return events


def find_tithi_boundaries(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_start: float,
    jd_end: float,
    location_id: str = "IMD_Central_Station",
    xtol_days: float = 1e-9,
) -> list[EventRecord]:
    span = float(profile.calendar_rules.tithi_span_deg.value or 12.0)
    return _find_angular_crossings(
        angle_fn=lambda t: engine.compute_state(profile, t).elongation_deg,
        jd_start=jd_start,
        jd_end=jd_end,
        step_deg=span,
        step_days=0.25,
        event_type="tithi_boundary",
        profile=profile,
        engine_id=engine.engine_id,
        location_id=location_id,
        xtol_days=xtol_days,
        source_rule_id="calendar_rules.tithi_span_deg",
        evidence_ids=profile.calendar_rules.tithi_span_deg.evidence_ids,
        sector_count=30,
    )


def find_conjunctions(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_start: float,
    jd_end: float,
    location_id: str = "IMD_Central_Station",
    xtol_days: float = 1e-9,
) -> list[EventRecord]:
    return _find_angular_crossings(
        angle_fn=lambda t: engine.compute_state(profile, t).elongation_deg,
        jd_start=jd_start,
        jd_end=jd_end,
        step_deg=360.0,
        step_days=1.0,
        event_type="lunar_conjunction",
        profile=profile,
        engine_id=engine.engine_id,
        location_id=location_id,
        xtol_days=xtol_days,
        source_rule_id="calendar_rules.month_reckoning",
        evidence_ids=profile.calendar_rules.month_reckoning.evidence_ids,
        sector_count=1,
    )


def find_solar_ingresses(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_start: float,
    jd_end: float,
    location_id: str = "IMD_Central_Station",
    xtol_days: float = 1e-9,
) -> list[EventRecord]:
    return _find_angular_crossings(
        angle_fn=lambda t: engine.compute_state(profile, t).sun_sidereal_lon_deg,
        jd_start=jd_start,
        jd_end=jd_end,
        step_deg=30.0,
        step_days=1.0,
        event_type="solar_ingress",
        profile=profile,
        engine_id=engine.engine_id,
        location_id=location_id,
        xtol_days=xtol_days,
        source_rule_id="sidereal.ayanamsa_model",
        evidence_ids=profile.sidereal.ayanamsa_model.evidence_ids,
        sector_count=12,
    )


def find_nakshatra_boundaries(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_start: float,
    jd_end: float,
    location_id: str = "IMD_Central_Station",
    xtol_days: float = 1e-9,
) -> list[EventRecord]:
    if profile.calendar_rules.nakshatra_span_deg.status == EvidenceStatus.UNRESOLVED:
        return []
    span = float(profile.calendar_rules.nakshatra_span_deg.value or (360.0 / 27.0))
    return _find_angular_crossings(
        angle_fn=lambda t: engine.compute_state(profile, t).moon_sidereal_lon_deg,
        jd_start=jd_start,
        jd_end=jd_end,
        step_deg=span,
        step_days=0.25,
        event_type="nakshatra_boundary",
        profile=profile,
        engine_id=engine.engine_id,
        location_id=location_id,
        xtol_days=xtol_days,
        source_rule_id="calendar_rules.nakshatra_span_deg",
        evidence_ids=profile.calendar_rules.nakshatra_span_deg.evidence_ids,
        sector_count=27,
    )


def find_yoga_boundaries(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_start: float,
    jd_end: float,
    location_id: str = "IMD_Central_Station",
    xtol_days: float = 1e-9,
) -> list[EventRecord]:
    if profile.calendar_rules.yoga_span_deg.status == EvidenceStatus.UNRESOLVED:
        return []
    span = float(profile.calendar_rules.yoga_span_deg.value or (360.0 / 27.0))
    return _find_angular_crossings(
        angle_fn=lambda t: engine.compute_state(profile, t).yoga_sum_deg,
        jd_start=jd_start,
        jd_end=jd_end,
        step_deg=span,
        step_days=0.25,
        event_type="yoga_boundary",
        profile=profile,
        engine_id=engine.engine_id,
        location_id=location_id,
        xtol_days=xtol_days,
        source_rule_id="calendar_rules.yoga_span_deg",
        evidence_ids=profile.calendar_rules.yoga_span_deg.evidence_ids,
        sector_count=27,
    )


def find_local_sunrise_sunset(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    year: int,
    month: int,
    day: int,
    location: Location,
    xtol_days: float = 1e-8,
    include_sunset: bool = True,
) -> tuple[EventRecord, EventRecord | None]:
    """Compute sunrise and sunset on the declared civil date (in local timezone)."""
    jd_0h_local = gregorian_to_jd(year, month, float(day)) - location.utc_offset_hours / 24.0
    dep = float(profile.observer.solar_depression_deg.value or 0.0)

    def alt_fn(t: float) -> float:
        return engine.solar_altitude_deg(profile, t, location) - dep

    # Fast narrow scan around local mean 04:30-07:30 sunrise and 16:30-19:30 sunset (9 pts vs 29),
    # with automatic fallback to wide [00:30-11:30] / [12:30-23:30] LMT for high-latitude locations.
    lmt_offset_days = location.longitude_deg / 360.0
    jd_0h_lmt = gregorian_to_jd(year, month, float(day)) - lmt_offset_days
    rise_grid_fast = np.linspace(jd_0h_lmt + 4.5 / 24.0, jd_0h_lmt + 7.5 / 24.0, 7)
    set_grid_fast = np.linspace(jd_0h_lmt + 16.5 / 24.0, jd_0h_lmt + 19.5 / 24.0, 7)
    rise_grid_wide = np.linspace(jd_0h_lmt + 0.5 / 24.0, jd_0h_lmt + 11.5 / 24.0, 45)
    set_grid_wide = np.linspace(jd_0h_lmt + 12.5 / 24.0, jd_0h_lmt + 23.5 / 24.0, 45)

    def _solve_horizon(grid_fast: np.ndarray, grid_wide: np.ndarray, ev_type: EventType, rising: bool) -> EventRecord:
        for grid in (grid_fast, grid_wide):
            vals = [alt_fn(float(t)) for t in grid]
            for i in range(len(grid) - 1):
                cond = (vals[i] <= 0.0 <= vals[i + 1]) if rising else (vals[i] >= 0.0 >= vals[i + 1])
                if cond:
                    t0, t1 = float(grid[i]), float(grid[i + 1])
                    root, res_val, iters = _bracketed_solve(alt_fn, t0, t1, xtol_days=xtol_days)
                    eps = 1.0 / 1440.0
                    deriv = (alt_fn(root + eps) - alt_fn(root - eps)) / (2.0 * eps)
                    return EventRecord(
                        event_id=f"{ev_type}_{profile.profile_id}_{location.location_id}_{year:04d}-{month:02d}-{day:02d}",
                        event_type=ev_type,
                        profile_id=profile.profile_id,
                        profile_version=profile.version,
                        engine_id=engine.engine_id,
                        location_id=location.location_id,
                        jd_ut=root,
                        ist_iso=jd_to_ist_iso(root),
                        target_deg=dep,
                        bracket_a_jd=t0,
                        bracket_b_jd=t1,
                        residual_deg=abs(res_val),
                        iterations=iters,
                        tolerance_days=xtol_days,
                        derivative_deg_per_day=deriv,
                        source_rule_id="observer.sunrise_definition",
                        evidence_ids=profile.observer.sunrise_definition.evidence_ids,
                    )
        raise RuntimeError(f"Could not bracket {ev_type} on {year}-{month:02d}-{day:02d} at {location.location_id}")

    sunrise_ev = _solve_horizon(rise_grid_fast, rise_grid_wide, "local_sunrise", rising=True)
    sunset_ev = (
        _solve_horizon(set_grid_fast, set_grid_wide, "local_sunset", rising=False)
        if include_sunset
        else None
    )
    return sunrise_ev, sunset_ev
