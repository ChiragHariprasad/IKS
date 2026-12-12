"""Sunrise and event-time uncertainty budget, and a cross-engine test of boundary-margin risk prediction."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_fault_study import Ephemeris  # noqa: E402

from beyond_panchanga.time.scales import gregorian_to_jd, load_benchmark_locations  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HIMALAYA = {"Leh": (34.15, 77.58, 3500.0)}


def refraction_arcmin(pressure_hpa: float, temperature_c: float) -> float:
    """Horizon refraction scaled from 34' at 1010 hPa and 10 C (the usual almanac scaling)."""
    return 34.0 * pressure_hpa / 1010.0 * 283.0 / (273.0 + temperature_c)


def main() -> None:
    out: dict = {"sunrise": {}}
    eph = Ephemeris("skyfield_de440s", gregorian_to_jd(2024, 2, 20), gregorian_to_jd(2027, 4, 20))
    ae = Ephemeris("astronomy_engine_vsop", gregorian_to_jd(2024, 2, 20), gregorian_to_jd(2027, 4, 20))
    loc = load_benchmark_locations(ROOT)
    sites = {k: (loc[k].latitude_deg, loc[k].longitude_deg, 0.0) for k in ("IMD_Central_Station", "Chennai", "Delhi")} | HIMALAYA

    def sunrise_s(lat, lon, alt_arcmin, jd0):
        la = np.radians(lat)
        t = jd0 + 0.25 - lon / 360
        for _ in range(5):
            e, d = eph.eot_dec(t)
            h = np.degrees(np.arccos((np.sin(np.radians(alt_arcmin / 60)) - np.sin(la) * np.sin(d)) / (np.cos(la) * np.cos(d))))
            t = jd0 + 0.5 - lon / 360 - e - h / 360
        return float((t - jd0) * 86400)

    half = 1 / np.sqrt(3)  # rectangular half-width to standard uncertainty
    for name, (lat, lon, h) in sites.items():
        for label, ymd in (("equinox", (2026, 3, 22)), ("June solstice", (2026, 6, 21)), ("December solstice", (2026, 12, 21))):
            jd0 = gregorian_to_jd(*ymd)
            base = sunrise_s(lat, lon, -50.0, jd0)
            per_arcmin = abs(sunrise_s(lat, lon, -51.0, jd0) - base)
            p = 1013.25 * np.exp(-h / 8400.0)
            lo, hi = refraction_arcmin(p, 45.0 if h == 0 else 20.0), refraction_arcmin(p, 5.0 if h == 0 else -15.0)
            row = {
                "seconds_per_arcmin_altitude": per_arcmin,
                "station_coordinates_0.5arcmin": float(np.hypot(sunrise_s(lat + 0.5 / 60, lon, -50, jd0) - base, sunrise_s(lat, lon + 0.5 / 60, -50, jd0) - base) * half),
                "temperature_range": (hi - lo) / 2 * half * per_arcmin,
                "observer_height_0_10m_dip": 1.76 * np.sqrt(10.0) / 2 * half * per_arcmin,
                "solar_semidiameter_annual": 0.27 * half * per_arcmin,
                "printing_to_one_minute": 30 * half,
            }
            row["combined_physical"] = float(np.sqrt(sum(row[k] ** 2 for k in ("station_coordinates_0.5arcmin", "temperature_range", "observer_height_0_10m_dip", "solar_semidiameter_annual"))))
            row["convention_47_vs_50_arcmin"] = 3 * per_arcmin
            if h:
                row["mean_refraction_arcmin"] = (lo + hi) / 2
                row["shift_from_sea_level_refraction"] = (34 - (lo + hi) / 2) * per_arcmin
            out["sunrise"][f"{name}, {label}"] = {k: float(v) for k, v in row.items()}

    # Event times: each angular input divided by the mean rate of the angle that defines the element.
    rate = {"tithi": 0.5079, "nakshatra": 0.5490, "yoga": 0.5901}  # arcsec of angle per second of time
    anchor = json.loads((ROOT / "results/processed/e1_residual_mechanisms.json").read_text(encoding="utf-8"))["anchor"]["imd_eq5"]
    wide, narrow = 0.5, (anchor["upper_arcsec"] - anchor["lower_arcsec"]) / 2
    out["events"] = {k: {"anchor_rounding_0.5arcsec_s": m * wide * half / rate[k], "anchor_after_24_printed_values_s": m * narrow * half / rate[k],
                         "lunar_ephemeris_0.23arcsec_s": 0.233 / rate[k], "printing_to_one_minute_s": 30 * half}
                     for k, m in (("tithi", 0), ("nakshatra", 1), ("yoga", 2))}

    # Margin as a risk score. Error model from Saka 1948; tested on Saka 1946 against the other engine's labels.
    dev = gregorian_to_jd(2026, 3, 22) + np.linspace(0, 365, 20000)
    el = lambda e, t: e.moon(t) - e.sun(t)
    delta = el(ae, dev) - el(eph, dev)
    delta -= 360 * np.round(delta / 360)
    rng = np.random.default_rng(20261212)
    t = gregorian_to_jd(2024, 3, 21) + rng.uniform(0, 365, 2_000_000)
    a, b = el(eph, t) % 360, el(ae, t) % 360
    to_next, to_prev = 12 - a % 12, a % 12
    sample = np.sort(delta)
    above = 1 - np.searchsorted(sample, to_next, side="left") / len(sample)
    below = np.searchsorted(sample, -to_prev, side="right") / len(sample)
    risk = above + below
    differ = np.floor(a / 12) != np.floor(b / 12)
    flagged = risk > 0
    out["margin_risk"] = {"instants": len(t), "engine_difference_rms_arcsec_1948": float(np.sqrt(np.mean(delta ** 2)) * 3600), "observed_disagreements": int(differ.sum()),
                          "predicted_disagreements": float(risk.sum()), "instants_with_nonzero_risk": int(flagged.sum()), "disagreements_outside_risk_set": int((differ & ~flagged).sum()),
                          "bins": []}
    for lo, hi in ((0, 0.1), (0.1, 0.3), (0.3, 0.6), (0.6, 0.9), (0.9, 1.01)):
        m = flagged & (risk > lo) & (risk <= hi)
        out["margin_risk"]["bins"].append({"risk": [lo, min(hi, 1)], "n": int(m.sum()), "mean_predicted": float(risk[m].mean()) if m.any() else None, "observed": float(differ[m].mean()) if m.any() else None})
    (ROOT / "results/processed/e5_uncertainty_budget.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
