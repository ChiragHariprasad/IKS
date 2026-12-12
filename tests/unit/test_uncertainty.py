"""The uncertainty module had no tests until a mutation run left every one of its mutants alive."""
import math
from pathlib import Path

import pytest

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.events import find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations
from beyond_panchanga.uncertainty.analysis import (
    discrete_convention_scenarios,
    evaluate_boundary_instability,
    historical_parameter_interval_sweep,
    solver_tolerance_sweep,
    sunrise_coordinate_gum_sensitivity,
)

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def ctx():
    reg = ProfileRegistry(ROOT / "data/profiles")
    return {"reg": reg, "imd": reg.get("imd_pac_variable_ayanamsa_de440_v1"), "de": get_engine("skyfield_de440s", ROOT),
            "sid": get_engine("siddhanta_exact", ROOT), "locs": load_benchmark_locations(ROOT)}


def test_sunrise_jacobian_matches_spherical_trigonometry(ctx):
    delhi = ctx["locs"]["Delhi"]
    r = sunrise_coordinate_gum_sensitivity(ctx["de"], ctx["imd"], 2026, 6, 21, delhi, coord_sigma_arcmin=0.5, mc_samples=4000)
    assert r.jacobian_lon_sec_per_arcmin == pytest.approx(-4.0, abs=0.02)  # 1 arcmin of longitude is 4 s of time
    # cos H = (sin a - sin p sin d) / (cos p cos d); sunrise moves by -dH, 240 s per degree.
    d, a = math.radians(23.436), math.radians(-47 / 60)

    def hour_angle(lat):
        return math.degrees(math.acos((math.sin(a) - math.sin(math.radians(lat)) * math.sin(d)) / (math.cos(math.radians(lat)) * math.cos(d))))

    expected = -240 * (hour_angle(delhi.latitude_deg + 1 / 120) - hour_angle(delhi.latitude_deg - 1 / 120))
    assert r.jacobian_lat_sec_per_arcmin == pytest.approx(expected, abs=0.02)
    u = 0.5 / math.sqrt(3) * math.hypot(r.jacobian_lat_sec_per_arcmin, r.jacobian_lon_sec_per_arcmin)
    assert r.half_width_seconds == pytest.approx(u, rel=1e-9)
    assert r.mc_sigma_seconds == pytest.approx(u, rel=0.04)
    assert r.mc_q025_seconds == pytest.approx(-r.mc_q975_seconds, rel=0.06)
    wider = sunrise_coordinate_gum_sensitivity(ctx["de"], ctx["imd"], 2026, 6, 21, delhi, coord_sigma_arcmin=1.0, distribution="gaussian_sigma")
    assert wider.half_width_seconds == pytest.approx(2 * math.sqrt(3) * u, rel=1e-6)
    assert (wider.lower_bound, wider.upper_bound) == pytest.approx((-1.96 * wider.half_width_seconds, 1.96 * wider.half_width_seconds))


def test_boundary_instability_follows_distance_to_the_boundary(ctx):
    jd = gregorian_to_jd(2026, 3, 22)
    edge = find_tithi_boundaries(ctx["de"], ctx["imd"], jd, jd + 2)[0].jd_ut
    near = evaluate_boundary_instability(ctx["de"], ctx["imd"], edge - 30 / 86400, perturbation_seconds=60.0)
    assert near.time_to_boundary_minutes == pytest.approx(0.5, abs=0.01)
    assert near.label_instability_scenario_fraction == pytest.approx(5.5 / 21, abs=0.03)  # offsets beyond +30 s on a 21-point grid
    assert 11 < near.phase_rate_deg_per_day < 15.5
    assert near.perturbed_distinct_tithis == [near.nominal_tithi_index, near.nominal_tithi_index % 30 + 1]
    after = evaluate_boundary_instability(ctx["de"], ctx["imd"], edge + 30 / 86400)
    assert after.angular_margin_deg == pytest.approx(near.angular_margin_deg, rel=0.02)
    far = evaluate_boundary_instability(ctx["de"], ctx["imd"], edge - 0.25)
    assert far.label_instability_scenario_fraction == 0 and far.time_to_boundary_minutes == pytest.approx(360, rel=0.02)


def test_solver_tolerance_and_discrete_scenarios(ctx):
    sweep = solver_tolerance_sweep(ctx["de"], ctx["imd"], gregorian_to_jd(2026, 3, 22.6), "IMD_Central_Station")
    assert [abs(s.nominal_value) <= t * 1.01 + 1e-4 for s, t in zip(sweep, (0.001, 0.1, 1.0, 10.0))] == [True] * 4
    assert all(s.lower_bound <= s.nominal_value <= s.upper_bound for s in sweep)
    rise = discrete_convention_scenarios(ctx["de"], [ctx["imd"], ctx["reg"].get("modern_de440_generic_0833_v1")], 2026, 3, 22, ctx["locs"]["IMD_Central_Station"])
    assert rise[0].nominal_value == 0 and -14 < rise[1].nominal_value < -12.5  # 3 arcmin at 4.35 s each
    variants = historical_parameter_interval_sweep(ctx["sid"], ctx["reg"].get("ardharatrike_paksa_v1"), gregorian_to_jd(2026, 3, 22.6), "IMD_Central_Station")
    assert len(variants) >= 2 and min(abs(v.nominal_value) for v in variants) < 1e-3 and max(abs(v.nominal_value) for v in variants) > 1
    assert historical_parameter_interval_sweep(ctx["de"], ctx["imd"], 2461121.5, "x") == []
