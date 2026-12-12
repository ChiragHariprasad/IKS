"""Five-class uncertainty and sensitivity analysis (Section 6.13, JCGM 100:2008 GUM + discrete scenario separation)."""
from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from beyond_panchanga.astronomy.base import BaseAstronomyEngine
from beyond_panchanga.calendar.assignment import evaluate_instant_elements
from beyond_panchanga.events.solver import find_local_sunrise_sunset, find_tithi_boundaries
from beyond_panchanga.profiles.models import CalendarProfile, ProfileType
from beyond_panchanga.provenance.models import EvidenceStatus
from beyond_panchanga.time.scales import Location, gregorian_to_jd, jd_to_datetime_utc

UncertaintyClass = Literal[
    "numerical_tolerance",
    "input_uncertainty_gum",
    "parameter_interval",
    "discrete_textual_variant",
    "boundary_instability_scenario",
    "discrete_convention_scenario",
]


class UncertaintyEstimate(BaseModel):
    case_id: str
    uncertainty_class: UncertaintyClass
    epistemic_type: Literal[
        "numerical_bound",
        "probabilistic_gum",
        "deterministic_interval",
        "discrete_textual_variant",
        "scenario_only",
    ]
    quantity: str
    nominal_value: float
    lower_bound: float
    upper_bound: float
    half_width_seconds: float
    jacobian_lat_sec_per_arcmin: float | None = None
    jacobian_lon_sec_per_arcmin: float | None = None
    mc_sigma_seconds: float | None = None
    mc_seed_sigmas_seconds: list[float] | None = None
    mc_sigma_se_seconds: float | None = None
    mc_q025_seconds: float | None = None
    mc_q975_seconds: float | None = None
    date_iso: str | None = None
    notes: str
    evidence_or_assumption: str


class BoundarySensitivityRecord(BaseModel):
    jd_ut: float
    angular_margin_deg: float
    phase_rate_deg_per_day: float
    time_to_boundary_minutes: float
    perturbation_seconds: float
    label_instability_scenario_fraction: float
    nominal_tithi_index: int
    perturbed_distinct_tithis: list[int] = Field(default_factory=list)


def solver_tolerance_sweep(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_anchor: float,
    location_id: str,
    tolerances_sec: tuple[float, ...] = (0.001, 0.1, 1.0, 10.0),
) -> list[UncertaintyEstimate]:
    """Class 1: Numerical tolerance & solver residual uncertainty."""
    ref_events = find_tithi_boundaries(
        engine, profile, jd_anchor - 0.5, jd_anchor + 1.5, location_id, xtol_days=1e-11
    )
    if not ref_events:
        return []
    ref = min(ref_events, key=lambda e: abs(e.jd_ut - jd_anchor))
    results: list[UncertaintyEstimate] = []
    for tol_s in tolerances_sec:
        xtol_d = tol_s / 86400.0
        evs = find_tithi_boundaries(
            engine, profile, jd_anchor - 0.5, jd_anchor + 1.5, location_id, xtol_days=xtol_d
        )
        ev = min(evs, key=lambda e: abs(e.jd_ut - ref.jd_ut))
        diff_s = (ev.jd_ut - ref.jd_ut) * 86400.0
        bound_s = abs(ev.residual_deg / max(abs(ev.derivative_deg_per_day), 1e-6)) * 86400.0
        results.append(
            UncertaintyEstimate(
                case_id=f"NUM-TOL-{tol_s}s",
                uncertainty_class="numerical_tolerance",
                epistemic_type="numerical_bound",
                quantity="tithi_boundary_offset_seconds",
                nominal_value=diff_s,
                lower_bound=diff_s - max(bound_s, tol_s),
                upper_bound=diff_s + max(bound_s, tol_s),
                half_width_seconds=max(abs(diff_s), bound_s),
                notes=f"brentq xtol={tol_s}s, iters={ev.iterations}, residual={ev.residual_deg:.2e} deg",
                evidence_or_assumption="Numerical root solver convergence bound",
            )
        )
    return results


def _vectorized_skyfield_sunrise_mc(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_nom: float,
    location: Location,
    d_phi_deg: np.ndarray,
    d_lam_deg: np.ndarray,
    span_seconds: float = 30.0,
) -> np.ndarray:
    """Fast vectorized ITRS polynomial-interpolated horizon solver with adaptive knot span."""
    from skyfield.api import wgs84
    from skyfield.framelib import itrs

    dep = float(profile.observer.solar_depression_deg.value or 0.0)
    span_s = max(30.0, float(span_seconds))
    n_knots = 25 if span_s > 60.0 else 13
    deg = 5 if span_s > 60.0 else 3
    dt_knots = np.linspace(-span_s, span_s, n_knots) / 86400.0
    t_knots = engine.ts.from_datetimes([jd_to_datetime_utc(float(jd_nom + d)) for d in dt_knots])
    topo0 = engine.earth + wgs84.latlon(
        location.latitude_deg, location.longitude_deg, elevation_m=location.elevation_m
    )
    geo0_itrs = wgs84.latlon(
        location.latitude_deg, location.longitude_deg, elevation_m=location.elevation_m
    ).itrs_xyz.km[:, None]
    r_sun_k = topo0.at(t_knots).observe(engine.sun).apparent().frame_xyz(itrs).km + geo0_itrs
    coeffs = [np.polyfit(dt_knots, r_sun_k[i], deg) for i in range(3)]

    lat_a = location.latitude_deg + d_phi_deg
    lon_a = location.longitude_deg + d_lam_deg
    ox, oy, oz = wgs84.latlon(lat_a, lon_a, elevation_m=location.elevation_m).itrs_xyz.km
    lat_r = np.deg2rad(lat_a)
    lon_r = np.deg2rad(lon_a)
    ux = np.cos(lat_r) * np.cos(lon_r)
    uy = np.cos(lat_r) * np.sin(lon_r)
    uz = np.sin(lat_r)

    def _f(ov: np.ndarray) -> np.ndarray:
        sx, sy, sz = (np.polyval(c, ov) for c in coeffs)
        dx, dy, dz = sx - ox, sy - oy, sz - oz
        return np.rad2deg(np.arcsin((dx * ux + dy * uy + dz * uz) / np.sqrt(dx * dx + dy * dy + dz * dz))) - dep

    off_d = np.zeros_like(lat_a, dtype=float)
    eps = 1e-7
    for _ in range(7):
        fv = _f(off_d)
        dfv = (_f(off_d + eps) - _f(off_d - eps)) / (2.0 * eps)
        off_d -= fv / dfv
    return off_d * 86400.0


def sunrise_coordinate_gum_sensitivity(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    year: int,
    month: int,
    day: int,
    location: Location,
    coord_sigma_arcmin: float | None = None,
    distribution: Literal["rectangular_halfwidth", "gaussian_sigma"] = "rectangular_halfwidth",
    mc_samples: int = 0,
    seed: int = 20261204,
    mc_seeds: tuple[int, ...] | None = None,
) -> UncertaintyEstimate:
    """Class 2: Parametric coordinate-sensitivity propagation via GUM (JCGM 100:2008) & JCGM 101 MC.

    Station coordinates carry no official error bar; +/-1' represents an explicit parametric half-width
    scenario. Under a rectangular half-width +/-a, standard uncertainty is u = a / sqrt(3). Under a
    Gaussian sigma assumption, u = a. Central finite differences compute J = [dt/dphi, dt/dlambda].
    """
    half_width_arcmin = coord_sigma_arcmin if coord_sigma_arcmin is not None else location.coordinate_precision_arcmin
    if not math.isfinite(half_width_arcmin) or half_width_arcmin < 0:
        raise ValueError(f"Coordinate uncertainty must be finite and non-negative, got {half_width_arcmin}")
    if distribution not in ("rectangular_halfwidth", "gaussian_sigma"):
        raise ValueError(f"Unknown distribution: {distribution}")
    h_arcmin = 0.25
    h_deg = h_arcmin / 60.0
    r0, _ = find_local_sunrise_sunset(engine, profile, year, month, day, location)

    r_lat_p, _ = find_local_sunrise_sunset(
        engine, profile, year, month, day, location.model_copy(update={"latitude_deg": location.latitude_deg + h_deg})
    )
    r_lat_m, _ = find_local_sunrise_sunset(
        engine, profile, year, month, day, location.model_copy(update={"latitude_deg": location.latitude_deg - h_deg})
    )
    r_lon_p, _ = find_local_sunrise_sunset(
        engine, profile, year, month, day, location.model_copy(update={"longitude_deg": location.longitude_deg + h_deg})
    )
    r_lon_m, _ = find_local_sunrise_sunset(
        engine, profile, year, month, day, location.model_copy(update={"longitude_deg": location.longitude_deg - h_deg})
    )

    j_lat = ((r_lat_p.jd_ut - r_lat_m.jd_ut) * 86400.0) / (2.0 * h_arcmin)
    j_lon = ((r_lon_p.jd_ut - r_lon_m.jd_ut) * 86400.0) / (2.0 * h_arcmin)

    if distribution == "rectangular_halfwidth":
        u_coord = half_width_arcmin / math.sqrt(3.0)
        dist_desc = f"Type-B rectangular U(-{half_width_arcmin:.2f}', +{half_width_arcmin:.2f}'), u=a/sqrt(3)={u_coord:.4f}'"
    else:
        u_coord = half_width_arcmin
        dist_desc = f"Parametric Gaussian N(0, ({half_width_arcmin:.2f}')^2)"

    # J Sigma J^T under independent coordinate errors: Sigma = diag(u_coord^2, u_coord^2)
    combined_sigma_s = math.sqrt((j_lat * u_coord) ** 2 + (j_lon * u_coord) ** 2)
    if distribution == "rectangular_halfwidth":
        # Convolution of nearly-rectangular longitudinal dominance gives 95% ~ +/- (0.95 * |j_lon|*a + |j_lat|*a_eff)
        # Keep exact 1.96 * u_c normal approximation AND override with MC quantiles when mc_samples > 0
        lo_b, hi_b = -1.96 * combined_sigma_s, 1.96 * combined_sigma_s
    else:
        lo_b, hi_b = -1.96 * combined_sigma_s, 1.96 * combined_sigma_s

    mc_sigma: float | None = None
    mc_seed_sigmas: list[float] | None = None
    mc_sigma_se: float | None = None
    mc_q025: float | None = None
    mc_q975: float | None = None
    if mc_samples > 0:
        if mc_seeds is not None:
            rng_streams = [np.random.default_rng(s_val) for s_val in mc_seeds]
        else:
            rng_streams = [np.random.default_rng(child_ss) for child_ss in np.random.SeedSequence(seed).spawn(3)]
        span_s = max(30.0, 2.5 * half_width_arcmin * (abs(j_lat) + abs(j_lon)))
        seed_sigmas: list[float] = []
        primary_deltas: np.ndarray | None = None
        for rng in rng_streams:
            if distribution == "rectangular_halfwidth":
                d_phi = rng.uniform(-half_width_arcmin, half_width_arcmin, size=mc_samples) / 60.0
                d_lam = rng.uniform(-half_width_arcmin, half_width_arcmin, size=mc_samples) / 60.0
            else:
                d_phi = rng.normal(0.0, half_width_arcmin, size=mc_samples) / 60.0
                d_lam = rng.normal(0.0, half_width_arcmin, size=mc_samples) / 60.0
            if engine.engine_id == "skyfield_de440s":
                deltas_i = _vectorized_skyfield_sunrise_mc(
                    engine, profile, r0.jd_ut, location, d_phi, d_lam, span_seconds=span_s
                )
            else:
                deltas_i = np.empty(mc_samples, dtype=float)
                for idx in range(mc_samples):
                    loc_i = location.model_copy(
                        update={
                            "latitude_deg": location.latitude_deg + float(d_phi[idx]),
                            "longitude_deg": location.longitude_deg + float(d_lam[idx]),
                        }
                    )
                    ri, _ = find_local_sunrise_sunset(engine, profile, year, month, day, loc_i)
                    deltas_i[idx] = (ri.jd_ut - r0.jd_ut) * 86400.0
            seed_sigmas.append(float(np.std(deltas_i, ddof=1)))
            if primary_deltas is None:
                primary_deltas = deltas_i
        assert primary_deltas is not None
        mc_seed_sigmas = seed_sigmas
        mc_sigma = float(np.mean(seed_sigmas)) if len(seed_sigmas) > 1 else seed_sigmas[0]
        mc_sigma_se = (
            float(np.std(seed_sigmas, ddof=1))
            if len(seed_sigmas) > 1
            else float(mc_sigma / math.sqrt(2.0 * max(mc_samples - 1, 1)))
        )
        mc_q025 = float(np.percentile(primary_deltas, 2.5))
        mc_q975 = float(np.percentile(primary_deltas, 97.5))
        lo_b, hi_b = mc_q025, mc_q975

    d_str = f"{year:04d}-{month:02d}-{day:02d}"
    return UncertaintyEstimate(
        case_id=f"GUM-LOC-{location.location_id}-{d_str}",
        uncertainty_class="input_uncertainty_gum",
        epistemic_type="probabilistic_gum",
        quantity="sunrise_time_sigma_seconds",
        nominal_value=0.0,
        lower_bound=lo_b,
        upper_bound=hi_b,
        half_width_seconds=combined_sigma_s,
        jacobian_lat_sec_per_arcmin=j_lat,
        jacobian_lon_sec_per_arcmin=j_lon,
        mc_sigma_seconds=mc_sigma,
        mc_seed_sigmas_seconds=mc_seed_sigmas,
        mc_sigma_se_seconds=mc_sigma_se,
        mc_q025_seconds=mc_q025,
        mc_q975_seconds=mc_q975,
        date_iso=d_str,
        notes=f"{dist_desc}; J=[{j_lat:+.3f}, {j_lon:+.3f}] s/arcmin"
        + (
            f"; MC(N={mc_samples}, seeds={len(mc_seed_sigmas or [])}) std={mc_sigma:.4f}s (spread={mc_sigma_se:.4f}s)"
            if mc_sigma is not None
            else ""
        ),
        evidence_or_assumption=(
            f"Parametric +/-{half_width_arcmin}' coordinate sensitivity scenario (station metadata omits formal error bars; "
            f"JCGM 100:2008 / 101:2008)"
        ),
    )


def historical_parameter_interval_sweep(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_anchor: float,
    location_id: str,
) -> list[UncertaintyEstimate]:
    """Class 3: Explicit discrete textual/commentary parameter variant branches (never continuous random bounds)."""
    if profile.manda is None:
        return []
    discrete = profile.manda.sun_apogee_deg.discrete_variants
    bounds = profile.manda.sun_apogee_deg.interval_bounds
    nominal = float(profile.manda.sun_apogee_deg.value)
    candidates: list[float] = []
    if discrete:
        candidates = list(discrete)
    elif bounds:
        candidates = [bounds[0], bounds[1]]
    else:
        return []

    def _solve_at_apogee(val: float) -> float:
        p_mod = profile.model_copy(
            update={
                "profile_type": ProfileType.SYNTHETIC,
                "manda": profile.manda.model_copy(
                    update={
                        "sun_apogee_deg": profile.manda.sun_apogee_deg.model_copy(
                            update={"value": val, "status": EvidenceStatus.EXPERIMENTAL_ASSUMPTION}
                        )
                    }
                ),
            }
        )
        evs = find_tithi_boundaries(engine, p_mod, jd_anchor - 0.5, jd_anchor + 1.5, location_id)
        return min(evs, key=lambda e: abs(e.jd_ut - jd_anchor)).jd_ut

    t_nom = _solve_at_apogee(nominal)
    results: list[UncertaintyEstimate] = []
    for alt_val in candidates:
        t_alt = _solve_at_apogee(float(alt_val))
        delta_s = (t_alt - t_nom) * 86400.0
        results.append(
            UncertaintyEstimate(
                case_id=f"TEXT-VAR-{profile.profile_id}-{alt_val:.4f}",
                uncertainty_class="discrete_textual_variant",
                epistemic_type="discrete_textual_variant",
                quantity="tithi_boundary_shift_seconds",
                nominal_value=delta_s,
                lower_bound=delta_s,
                upper_bound=delta_s,
                half_width_seconds=abs(delta_s),
                notes=(
                    f"Discrete documented reading Sun mandocca={alt_val:.4f} deg vs primary {nominal:.4f} deg "
                    "(distinct textual witnesses, not a continuous distribution)"
                ),
                evidence_or_assumption="; ".join(profile.manda.sun_apogee_deg.evidence_ids),
            )
        )
    return results


def evaluate_boundary_instability(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_ut: float,
    perturbation_seconds: float = 60.0,
    n_grid: int = 21,
) -> BoundarySensitivityRecord:
    """Class 4: Boundary proximity m(t), time-to-boundary tau_b, and deterministic scenario instability B."""
    span = float(profile.calendar_rules.tithi_span_deg.value or 12.0)
    el0 = evaluate_instant_elements(engine, profile, jd_ut)
    rem = el0.elongation_deg % span
    margin_deg = min(rem, span - rem)

    eps_d = 1.0 / 1440.0
    s_prev = engine.compute_state(profile, jd_ut - eps_d)
    s_next = engine.compute_state(profile, jd_ut + eps_d)
    rate_deg_per_day = ((s_next.elongation_deg - s_prev.elongation_deg + 180.0) % 360.0 - 180.0) / (2.0 * eps_d)
    tau_min = (margin_deg / max(abs(rate_deg_per_day), 1e-6)) * 1440.0

    # Deterministic scenario sweep across [-perturbation_seconds, +perturbation_seconds]
    offsets_d = np.linspace(-perturbation_seconds, perturbation_seconds, n_grid) / 86400.0
    perturbed_tithis = [
        evaluate_instant_elements(engine, profile, jd_ut + float(dt_d)).tithi_index
        for dt_d in offsets_d
    ]
    instab_frac = sum(1 for t in perturbed_tithis if t != el0.tithi_index) / len(perturbed_tithis)
    return BoundarySensitivityRecord(
        jd_ut=jd_ut,
        angular_margin_deg=margin_deg,
        phase_rate_deg_per_day=rate_deg_per_day,
        time_to_boundary_minutes=tau_min,
        perturbation_seconds=perturbation_seconds,
        label_instability_scenario_fraction=instab_frac,
        nominal_tithi_index=el0.tithi_index,
        perturbed_distinct_tithis=sorted(set(perturbed_tithis)),
    )


def discrete_convention_scenarios(
    engine: BaseAstronomyEngine,
    profiles: list[CalendarProfile],
    year: int,
    month: int,
    day: int,
    location: Location,
) -> list[UncertaintyEstimate]:
    """Class 5: Discrete convention alternatives kept explicitly scenario_only (never probabilistic)."""
    rises: list[tuple[str, float, list[str]]] = []
    for p in profiles:
        r, _ = find_local_sunrise_sunset(engine, p, year, month, day, location)
        rises.append((p.profile_id, r.jd_ut * 86400.0, p.observer.sunrise_definition.evidence_ids))
    base_val = rises[0][1]
    out: list[UncertaintyEstimate] = []
    for pid, val, ev in rises:
        diff_s = val - base_val
        out.append(
            UncertaintyEstimate(
                case_id=f"SCEN-{pid}",
                uncertainty_class="discrete_convention_scenario",
                epistemic_type="scenario_only",
                quantity="sunrise_delta_vs_baseline_seconds",
                nominal_value=diff_s,
                lower_bound=diff_s,
                upper_bound=diff_s,
                half_width_seconds=0.0,
                notes=f"Discrete convention branch {pid} (not a random error bar)",
                evidence_or_assumption=", ".join(ev),
            )
        )
    return out
