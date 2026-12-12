"""Independent distribution checks for the reproduced sunrise uncertainty budget."""
from __future__ import annotations

import numpy as np

from common import ROOT, experiment, read_json, write_csv, write_json
from analyze_uncertainty_budget import HIMALAYA, refraction_arcmin
from faultlib import context

from beyond_panchanga.time.scales import gregorian_to_jd, load_benchmark_locations

SEED, N = 202612142, 30000
D = "uncertainty/physical_budget/"
REPLAY = "reproducibility/replays/budget/attempt-01/e5_uncertainty_budget.json"


def sunrise(eph, day, lat, lon, altitude):
    t = day + .25 - lon / 360
    la = np.radians(lat)
    for _ in range(5):
        e, d = eph.eot_dec(t)
        h = np.arccos((np.sin(np.radians(altitude / 60)) - np.sin(la) * np.sin(d)) / (np.cos(la) * np.cos(d)))
        t = day + .5 - lon / 360 - e - h / (2 * np.pi)
    return (t - day) * 86400


def main():
    with experiment("U92-physical-budget", "9.2", "What changes when physical uncertainty laws are propagated instead of uniform output half-widths?",
                    inputs=[f"reports/final_validation/{REPLAY}", "data/ephemerides/de440s.bsp"], seed=SEED,
                    frozen={"samples": N, "stations": ["IMD_Central_Station", "Delhi", "Chennai", "Leh"],
                            "temperature_range_c": {"sea_level": [5, 45], "Leh": [-15, 20]},
                            "height_range_m": [0, 10], "coordinate_half_width_arcmin": .5, "semidiameter_half_width_arcmin": .27,
                            "horizon_dip_arcmin_per_sqrt_meter": 1.76, "pressure_hpa_at_sea_level": 1013.25, "scale_height_m": 8400},
                    statistics="Independent rectangular inputs, finite differences and vectorized Monte Carlo",
                    limitations=["Pressure is a fixed site assumption. Heights and temperature ranges are scenarios. Terrain obstruction is outside the horizon model."]):
        original = read_json(REPLAY)["sunrise"]
        ephem, _, _ = context()
        locations = load_benchmark_locations(ROOT)
        all_sites = {k: (locations[k].latitude_deg, locations[k].longitude_deg, 0.0) for k in ("IMD_Central_Station", "Chennai", "Delhi")} | HIMALAYA
        rows, sums = [], []
        rng = np.random.default_rng(SEED)
        for name, (lat, lon, elevation) in all_sites.items():
            low_t, high_t = (-15, 20) if name == "Leh" else (5, 45)
            pressure = 1013.25 * np.exp(-elevation / 8400)
            mid_temp = (low_t + high_t) / 2
            center_refraction = refraction_arcmin(pressure, mid_temp)
            for label, ymd in (("equinox", (2026, 3, 22)), ("June solstice", (2026, 6, 21)), ("December solstice", (2026, 12, 21))):
                j = gregorian_to_jd(*ymd)
                solve = lambda la, lo, a: sunrise(ephem, j, la, lo, a)
                mid = solve(lat, lon, -50)
                da = (solve(lat, lon, -49.99) - solve(lat, lon, -50.01)) / .02
                dla = (solve(lat + 1 / 6000, lon, -50) - solve(lat - 1 / 6000, lon, -50)) / .02
                dlo = (solve(lat, lon + 1 / 6000, -50) - solve(lat, lon - 1 / 6000, -50)) / .02
                dt = (refraction_arcmin(pressure, mid_temp - .01) - refraction_arcmin(pressure, mid_temp + .01)) / .02 * da
                temper = rng.uniform(low_t, high_t, N)
                delta_temp = -(refraction_arcmin(pressure, temper) - center_refraction)
                heights = rng.uniform(0, 10, N)
                dip = 1.76 * np.sqrt(heights)
                mean_dip = 1.76 * 2 / 3 * np.sqrt(10)
                u_dip = 1.76 * np.sqrt(10 / 18)
                # For uniform height, E[sqrt(H)] = 2 sqrt(10)/3 and E[H] = 5.
                dlats, dlons, semis = [rng.uniform(-w, w, N) for w in (.5, .5, .27)]
                samples = [
                    ("latitude", "uniform ±0.5", "arcmin", .5 / np.sqrt(3), dla, solve(lat + dlats / 60, lon, -50)),
                    ("longitude", "uniform ±0.5", "arcmin", .5 / np.sqrt(3), dlo, solve(lat, lon + dlons / 60, -50)),
                    ("temperature", f"uniform [{low_t}, {high_t}]", "deg C", (high_t - low_t) / np.sqrt(12), dt, solve(lat, lon, -50 + delta_temp)),
                    ("height via horizon depression", "1.76 sqrt(H) with H uniform [0, 10] m", "arcmin", u_dip, -da, solve(lat, lon, -50 - dip + mean_dip)),
                    ("solar semidiameter", "uniform ±0.27", "arcmin", .27 / np.sqrt(3), -da, solve(lat, lon, -50 - semis)),
                ]
                gum = []
                for variable, dist, unit, u, sensitivity, sim in samples:
                    gum.append(abs(u * sensitivity))
                    rows.append({"site": name, "season": label, "input": variable, "distribution": dist, "unit": unit,
                                 "input_standard_uncertainty": u, "sensitivity_seconds_per_unit": sensitivity,
                                 "analytical_output_standard_uncertainty_s": gum[-1], "monte_carlo_standard_uncertainty_s": np.std(sim, ddof=1),
                                 "monte_carlo_mean_shift_s": np.mean(sim - mid), "pressure_hpa": pressure})
                sim = solve(lat + dlats / 60, lon + dlons / 60, -50 + delta_temp - dip + mean_dip - semis)
                previous = original[f"{name}, {label}"]
                sums.append({"site": name, "season": label, "legacy_quadrature_s": previous["combined_physical"],
                             "linearized_quadrature_s": np.linalg.norm(gum), "physical_monte_carlo_s": np.std(sim, ddof=1),
                             "half_sample_monte_carlo_s": np.std(sim[:N // 2], ddof=1),
                             "deterministic_47_minus_50_s": solve(lat, lon, -47) - mid,
                             "deterministic_legacy_magnitude_s": previous["convention_47_vs_50_arcmin"],
                             "rounding_standard_uncertainty_s": 30 / np.sqrt(3)})
        write_csv(D + "contributions.csv", rows)
        write_csv(D + "analytical_and_monte_carlo.csv", sums)
        write_json(D + "reference_assumptions.json", {"legacy": REPLAY, "temperature_range_c": {"Leh": [-15, 20], "others": [5, 45]},
                   "height_distribution_distinction": "Historical budget approximates dip as uniform between endpoints. This sensitivity uses uniform physical observer height, leading to a nonuniform dip.",
                   "printing": "minute rounding is reported separately", "47_vs_50": "deterministic comparison, outside quadrature"})


if __name__ == "__main__":
    main()
