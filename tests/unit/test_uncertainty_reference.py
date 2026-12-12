"""Reference tests of the uncertainty module. Every expected value comes from a closed form, never from the module itself."""
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.events import find_local_sunrise_sunset
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd
from beyond_panchanga.time.scales import Location
from beyond_panchanga.uncertainty import analysis as ua

ROOT = Path(__file__).resolve().parents[2]
REG = ProfileRegistry(ROOT / "data/profiles")
IMD = REG.get("imd_pac_variable_ayanamsa_de440_v1")
DAY = (2026, 3, 22)
JD0 = gregorian_to_jd(*DAY)
RATE, EDGE = 12.0, JD0 + 0.3  # elongation grows 12 deg/day and meets a Tithi boundary at EDGE
LAT_SLOPE = 2.0  # seconds of sunrise per arcmin of latitude in the linear world


class Linear:
    """A world with exact answers: constant rates, sunrise at 06:00 local mean time plus a term linear in latitude."""
    engine_id = "linear"

    def compute_state(self, profile, jd, scale="UT"):
        apogee = profile.manda.sun_apogee_deg.value if profile.manda else 0.0
        e = (60.0 + RATE * (jd - EDGE) + 0.01 * apogee) % 360
        return SimpleNamespace(elongation_deg=e, sun_sidereal_lon_deg=0.0, moon_sidereal_lon_deg=e, yoga_sum_deg=e, jd_ut=jd)

    def solar_altitude_deg(self, profile, jd, loc):
        rise = JD0 + 0.25 - loc.longitude_deg / 360 + LAT_SLOPE * (loc.latitude_deg - 20) * 60 / 86400
        return 360 * min(jd - rise, rise + 0.5 - jd) + profile.observer.solar_depression_deg.value


def place(lat=20.0, lon=80.0, **k):
    return Location(location_id="x", name="x", latitude_deg=lat, longitude_deg=lon, **k)


def gum(**k):
    return ua.sunrise_coordinate_gum_sensitivity(Linear(), IMD, *DAY, place(), **k)


def trapezoid_quantile(p, a, b):
    """Quantile of U(-a, a) + U(-b, b), a >= b, for a probability in the triangular lower tail."""
    assert p <= b / (2 * a)
    return -(a + b) + math.sqrt(8 * a * b * p)


def test_linear_world_gives_the_textbook_gum_numbers():
    r = gum(coord_sigma_arcmin=1.5)
    assert r.jacobian_lon_sec_per_arcmin == pytest.approx(-4.0, abs=2e-3)
    assert r.jacobian_lat_sec_per_arcmin == pytest.approx(LAT_SLOPE, abs=2e-3)
    sigma = 1.5 / math.sqrt(3) * math.sqrt(4.0**2 + LAT_SLOPE**2)  # rectangular half-width to standard uncertainty, independent inputs in quadrature
    assert r.half_width_seconds == pytest.approx(sigma, rel=1e-3)
    assert (r.lower_bound, r.upper_bound) == pytest.approx((-1.96 * sigma, 1.96 * sigma), rel=1e-3)
    assert r.nominal_value == 0 and r.mc_sigma_seconds is None and r.mc_q025_seconds is None
    assert r.case_id == "GUM-LOC-x-2026-03-22" and r.date_iso == "2026-03-22"
    assert gum(coord_sigma_arcmin=1.5, distribution="gaussian_sigma").half_width_seconds == pytest.approx(sigma * math.sqrt(3), rel=1e-3)


def test_default_half_width_is_the_station_precision():
    r = ua.sunrise_coordinate_gum_sensitivity(Linear(), IMD, *DAY, place(coordinate_precision_arcmin=0.3))
    assert r.half_width_seconds == pytest.approx(0.3 / math.sqrt(3) * math.sqrt(20), rel=1e-3)


def test_independent_inputs_are_not_treated_as_correlated():
    u = 1.0 / math.sqrt(3)
    s = gum(coord_sigma_arcmin=1.0, mc_samples=1500).mc_sigma_seconds
    assert s == pytest.approx(u * math.sqrt(20), rel=0.05)
    assert abs(s - u * (4 - LAT_SLOPE)) > 1 and abs(s - u * (4 + LAT_SLOPE)) > 0.5  # fully correlated, either sign


def test_monte_carlo_moments_quantiles_and_seeds():
    r = gum(coord_sigma_arcmin=1.0, mc_samples=1500, seed=5)
    assert len(r.mc_seed_sigmas_seconds) == 3 and r.mc_sigma_seconds == pytest.approx(np.mean(r.mc_seed_sigmas_seconds))
    assert r.mc_sigma_se_seconds == pytest.approx(np.std(r.mc_seed_sigmas_seconds, ddof=1))
    q = trapezoid_quantile(0.025, 4.0, LAT_SLOPE)
    assert (r.mc_q025_seconds, r.mc_q975_seconds) == pytest.approx((q, -q), abs=0.25)
    assert (r.lower_bound, r.upper_bound) == (r.mc_q025_seconds, r.mc_q975_seconds)
    assert gum(coord_sigma_arcmin=1.0, mc_samples=200, seed=5) == gum(coord_sigma_arcmin=1.0, mc_samples=200, seed=5)
    assert gum(coord_sigma_arcmin=1.0, mc_samples=200, seed=5).mc_sigma_seconds != gum(coord_sigma_arcmin=1.0, mc_samples=200, seed=6).mc_sigma_seconds
    one = gum(coord_sigma_arcmin=1.0, mc_samples=400, mc_seeds=(1,))
    assert one.mc_seed_sigmas_seconds == [one.mc_sigma_seconds] and one.mc_sigma_se_seconds == pytest.approx(one.mc_sigma_seconds / math.sqrt(2 * 399))
    g = gum(coord_sigma_arcmin=1.0, mc_samples=1500, distribution="gaussian_sigma")
    assert g.mc_sigma_seconds == pytest.approx(math.sqrt(20), rel=0.05) and g.mc_q975_seconds == pytest.approx(1.96 * math.sqrt(20), rel=0.1)


def test_zero_and_invalid_coordinate_uncertainty():
    r = gum(coord_sigma_arcmin=0.0, mc_samples=50)
    assert r.half_width_seconds == 0 and r.mc_sigma_seconds == pytest.approx(0, abs=1e-6) and (r.lower_bound, r.upper_bound) == pytest.approx((0, 0), abs=2e-2)
    for bad in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            gum(coord_sigma_arcmin=bad)
    with pytest.raises(ValueError):
        gum(coord_sigma_arcmin=1.0, distribution="triangular")


def hour_angle_deg(lat, dec, alt):
    la, d = math.radians(lat), math.radians(dec)
    return math.degrees(math.acos((math.sin(math.radians(alt)) - math.sin(la) * math.sin(d)) / (math.cos(la) * math.cos(d))))


@pytest.mark.parametrize(("lat", "elevation", "half_width"), [(13.0, 0.0, 1.0), (34.15, 3500.0, 0.5), (60.0, 0.0, 12.0)])
def test_vectorised_skyfield_solver_against_spherical_trigonometry(lat, elevation, half_width):
    de = get_engine("skyfield_de440s", ROOT)
    loc = place(lat, 80.0, elevation_m=elevation)
    rise, _ = find_local_sunrise_sunset(de, IMD, 2026, 6, 21, loc)
    dphi, dlam = np.array([half_width, -half_width, 0, 0, 0]) / 60, np.array([0, 0, half_width, -half_width, 0]) / 60
    got = ua._vectorized_skyfield_sunrise_mc(de, IMD, rise.jd_ut, loc, dphi, dlam, span_seconds=max(30, 12 * half_width))
    dec = 23.436  # solstice: the declination is stationary, so -240 s per degree of hour angle is exact enough
    h0 = hour_angle_deg(lat, dec, -47 / 60)
    want = [-240 * (hour_angle_deg(lat + s * half_width / 60, dec, -47 / 60) - h0) for s in (1, -1)] + [-4 * half_width, 4 * half_width, 0]
    assert got == pytest.approx(want, abs=0.02 + 0.002 * half_width)


def test_sunrise_moves_with_the_declared_altitude():
    """Refraction, semidiameter and horizon dip all enter through one altitude; d(sunrise)/d(altitude) is known."""
    de = get_engine("skyfield_de440s", ROOT)
    other = REG.get("modern_de440_generic_0833_v1")
    loc = place(28.65, 77.2167)
    t = {p.profile_id: find_local_sunrise_sunset(de, p, 2026, 6, 21, loc)[0].jd_ut for p in (IMD, other)}
    want = -240 * (hour_angle_deg(28.65, 23.436, -50 / 60) - hour_angle_deg(28.65, 23.436, -47 / 60))
    assert (t[other.profile_id] - t[IMD.profile_id]) * 86400 == pytest.approx(want, abs=0.05)


def test_no_sunrise_is_an_error_and_not_a_number():
    de = get_engine("skyfield_de440s", ROOT)
    with pytest.raises(RuntimeError, match="Could not bracket"):
        ua.sunrise_coordinate_gum_sensitivity(de, IMD, 2026, 6, 21, place(80.0, 15.0))


def test_boundary_record_on_a_uniform_motion():
    near = ua.evaluate_boundary_instability(Linear(), IMD, EDGE - 45 / 86400, perturbation_seconds=60.0)
    assert near.phase_rate_deg_per_day == pytest.approx(RATE, rel=1e-6)
    assert near.time_to_boundary_minutes == pytest.approx(0.75, rel=1e-4)
    assert near.angular_margin_deg == pytest.approx(RATE * 45 / 86400, rel=1e-4)
    assert near.label_instability_scenario_fraction == pytest.approx(3 / 21)  # +48, +54, +60 s
    assert (near.nominal_tithi_index, near.perturbed_distinct_tithis, near.perturbation_seconds) == (5, [5, 6], 60.0)
    after = ua.evaluate_boundary_instability(Linear(), IMD, EDGE + 45 / 86400, perturbation_seconds=60.0, n_grid=41)
    assert after.label_instability_scenario_fraction == pytest.approx(5 / 41) and after.perturbed_distinct_tithis == [5, 6]
    assert after.time_to_boundary_minutes == pytest.approx(0.75, rel=1e-4)
    middle = ua.evaluate_boundary_instability(Linear(), IMD, EDGE + 0.5, perturbation_seconds=0.0)
    assert middle.label_instability_scenario_fraction == 0 and middle.angular_margin_deg == pytest.approx(6.0) and middle.time_to_boundary_minutes == pytest.approx(720)
    wrap = EDGE + 25  # elongation returns to 0: the rate must survive the wrap
    assert ua.evaluate_boundary_instability(Linear(), IMD, wrap).phase_rate_deg_per_day == pytest.approx(RATE, rel=1e-6)


def test_solver_sweep_reports_the_larger_of_residual_and_tolerance():
    out = ua.solver_tolerance_sweep(Linear(), IMD, EDGE, "x", tolerances_sec=(0.5, 20.0))
    assert [o.case_id for o in out] == ["NUM-TOL-0.5s", "NUM-TOL-20.0s"]
    for o, tol in zip(out, (0.5, 20.0)):
        assert abs(o.nominal_value) < 1e-3  # a straight line is solved exactly
        assert (o.upper_bound - o.lower_bound) / 2 == pytest.approx(tol, abs=1e-3) and (o.upper_bound + o.lower_bound) / 2 == pytest.approx(o.nominal_value, abs=1e-9)
        assert o.half_width_seconds < 1e-3
    assert ua.solver_tolerance_sweep(Linear(), IMD, EDGE + 0.75, "x", (1.0,))[0].nominal_value == pytest.approx(0, abs=1e-3)

    class Still(Linear):
        def compute_state(self, profile, jd, scale="UT"):
            return SimpleNamespace(elongation_deg=5.0)
    assert ua.solver_tolerance_sweep(Still(), IMD, EDGE, "x") == []


def curved(tol):  # a root whose solver error is visible
    class Curved(Linear):
        def compute_state(self, profile, jd, scale="UT"):
            x = jd - EDGE
            return SimpleNamespace(elongation_deg=(60 + RATE * x + 40 * x**3) % 360)
    return ua.solver_tolerance_sweep(Curved(), IMD, EDGE, "x", (tol,))[0]


def test_solver_sweep_measures_a_real_residual():
    o = curved(600.0)  # ten minutes of tolerance
    true_error = abs(o.nominal_value)
    assert o.half_width_seconds == pytest.approx(true_error, rel=0.01)  # residual / rate is the time error near the root
    assert o.lower_bound <= 0 <= o.upper_bound


def test_textual_variants_shift_the_boundary_by_the_known_amount():
    base = REG.get("ardharatrike_paksa_v1")
    p = base.manda.sun_apogee_deg
    out = ua.historical_parameter_interval_sweep(Linear(), base, EDGE, "x")
    assert len(out) == len(p.discrete_variants)
    for o, v in zip(out, p.discrete_variants):
        want = -0.01 * (v - p.value) / RATE * 86400
        assert o.nominal_value == pytest.approx(want, abs=1e-3) and o.lower_bound == o.upper_bound == o.nominal_value
        assert o.half_width_seconds == pytest.approx(abs(want), abs=1e-3) and o.epistemic_type == "discrete_textual_variant"
    set_ = lambda **k: base.model_copy(update={"manda": base.manda.model_copy(update={"sun_apogee_deg": p.model_copy(update=k)})})
    bounds = ua.historical_parameter_interval_sweep(Linear(), set_(discrete_variants=[], interval_bounds=(p.value - 1, p.value + 2)), EDGE, "x")
    assert [b.nominal_value for b in bounds] == pytest.approx([72.0, -144.0], abs=1e-3)
    assert ua.historical_parameter_interval_sweep(Linear(), set_(discrete_variants=[], interval_bounds=None), EDGE, "x") == []


def test_conventions_stay_discrete():
    other = REG.get("modern_de440_generic_0833_v1")
    out = ua.discrete_convention_scenarios(get_engine("skyfield_de440s", ROOT), [IMD, other, IMD], *DAY, place())
    assert [o.case_id for o in out] == [f"SCEN-{p.profile_id}" for p in (IMD, other, IMD)] and out[0].nominal_value == out[2].nominal_value == 0
    for o in out:
        assert o.lower_bound == o.upper_bound == o.nominal_value and o.half_width_seconds == 0  # never an error bar
        assert o.epistemic_type == "scenario_only" and o.mc_sigma_seconds is None and o.jacobian_lat_sec_per_arcmin is None
