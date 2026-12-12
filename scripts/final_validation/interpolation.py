"""Time-grid interpolation diagnostics and Nirlon residual reconstruction."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline, PchipInterpolator

from common import OUT, ROOT, experiment, write_csv, write_json
from faultlib import context
from residuals import PROFILE, S46, S47, civil_jd, load

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import utc_to_tt_jd, wrap_180

DATA = "modern/residuals/all_events.parquet"
METHODS = ("linear", "cubic spline", "shape preserving")
I, N = "modern/interpolation/", "modern/nirlon/"
DEGREES = {"tithi": 12, "karana": 6, "nakshatra": 360 / 27, "yoga": 360 / 27, "solar_ingress": 30}


def curve(method, xs, ys):
    if method == "linear":
        return lambda ts: np.interp(ts, xs, ys, left=np.nan, right=np.nan)
    constructor = CubicSpline if method == "cubic spline" else PchipInterpolator
    return constructor(xs, ys, extrapolate=False)


def nirlon():
    from scipy.optimize import brentq

    with experiment("M43-nirlon-interpolation", "4.3,4.6", "Can daily Nirlon longitude differences explain printed event residuals?",
                    inputs=[S46, S47, f"reports/final_validation/{DATA}", f"data/profiles/{PROFILE}.yaml", "data/ephemerides/de440s.bsp"],
                    roles={S47: "published longitude reference for diagnostic correction; retrospective"},
                    frozen={"methods": METHODS, "withheld": ["every third interior epoch", "five interior contiguous 7-epoch blocks"],
                            "perturbation": "subtract sidereal model-minus-reference longitude residual once", "no_extrapolation": True},
                    tolerances={"root_bracket_s": 10, "root_xtol_s": 1e-5}):
        eng = get_engine("skyfield_de440s", ROOT)
        profile = ProfileRegistry(ROOT / "data/profiles").get(PROFILE)
        refs = load(S47)["nirlon_daily_0h_tt"]
        rows = []
        for r in refs:
            j = civil_jd(r["gregorian_date"])
            st = eng.compute_state(profile, j, scale="TT")
            nxt = eng.compute_state(profile, j + .01, scale="TT")
            s = float(wrap_180(st.sun_sidereal_lon_deg - r["sun_nirayana_deg"])) * 3600
            l = float(wrap_180(st.moon_sidereal_lon_deg - r["moon_nirayana_deg"])) * 3600
            speed = float(wrap_180(nxt.moon_sidereal_lon_deg - st.moon_sidereal_lon_deg)) / .01 / 24
            rows.append(r | {"jd_tt": j, "sun_residual_arcsec": s, "moon_residual_arcsec": l, "common_arcsec": (l + s) / 2,
                             "moon_minus_sun_arcsec": l - s, "lunar_speed_arcsec_s": speed})
        write_csv(N + "daily_angular_residuals.csv", rows)
        table = pd.DataFrame(rows)
        j = table.jd_tt.to_numpy()
        l, s = table.moon_residual_arcsec.to_numpy(), table.sun_residual_arcsec.to_numpy()
        ix = np.arange(len(j))
        splits = {"interleaved": ix[1:-1:3]} | {f"block_{i}": np.arange(a, a + 7) for i, a in enumerate(np.linspace(25, len(j) - 32, 5, dtype=int))}
        validation = []
        for fold, withheld in splits.items():
            train = ~np.isin(ix, withheld)
            for method in METHODS:
                for name, vals in (("sun", s), ("moon", l)):
                    predictions = curve(method, j[train], vals[train])(j[withheld])
                    validation.extend({"scheme": fold, "method": method, "body": name, "jd_tt": t, "reference_residual_arcsec": truth,
                                       "interpolated_arcsec": pred, "error_arcsec": pred - truth}
                                      for t, truth, pred in zip(j[withheld], vals[withheld], predictions))
        write_csv(N + "interpolation_validation.csv", validation)
        event = pd.read_parquet(OUT / DATA)
        event = event[event.element.isin(DEGREES) & event.computed_jd_tt.between(j[0] + .001, j[-1] - .001)]
        results = []
        for method in METHODS:
            sol, lun = curve(method, j, s), curve(method, j, l)
            for r in event.itertuples(index=False):
                t = r.computed_jd_utc
                target = r.event_index * DEGREES[r.element]
                def angle(tau):
                    x = t + tau / 86400
                    st = eng.compute_state(profile, x)
                    tt = utc_to_tt_jd(x)
                    sun = st.sun_sidereal_lon_deg - float(sol(tt)) / 3600
                    moon = st.moon_sidereal_lon_deg - float(lun(tt)) / 3600
                    arg = {"tithi": moon - sun, "karana": moon - sun, "nakshatra": moon, "yoga": moon + sun, "solar_ingress": sun}[r.element]
                    return float(wrap_180(arg - target))
                dt = brentq(angle, -10, 10, xtol=1e-5)
                after = r.residual_s + dt
                results.append({"id": r.reference_id, "element": r.element, "method": method, "date": r.date,
                                "original_jd_utc": t, "reconstructed_jd_utc": t + dt / 86400,
                                "root_shift_s": dt, "before_s": r.residual_s, "after_s": after})
        write_csv(N + "reconstructed_event_roots.csv", results)
        frame = pd.DataFrame(results)
        compared = []
        for (method, kind), f in frame.groupby(["method", "element"]):
            compared.append({"method": method, "element": kind, "n": len(f),
                             "mean_before_s": f.before_s.mean(), "mean_after_s": f.after_s.mean(),
                             "mae_before_s": f.before_s.abs().mean(), "mae_after_s": f.after_s.abs().mean(),
                             "sd_before_s": f.before_s.std(), "sd_after_s": f.after_s.std(),
                             "outside_30_before": int((f.before_s.abs() > 30).sum()), "outside_30_after": int((f.after_s.abs() > 30).sum())})
        write_csv(N + "original_vs_corrected_events.csv", compared)
        vs = pd.DataFrame(validation)
        errs = vs.groupby(["scheme", "method", "body"]).error_arcsec.apply(lambda x: float(np.sqrt(np.mean(x ** 2))))
        write_json(N + "interpolation_error_summary.json", {"fold_rms_arcsec": [{"fold": a, "method": b, "body": c, "rms_arcsec": v} for (a, b, c), v in errs.items()],
                   "lunar_speed_slope_s": np.polyfit(table.lunar_speed_arcsec_s, l, 1)[0],
                   "n_longitudes": len(table), "limitation": "Daily sampling can alias sub-daily ephemeris differences. Corrected event roots are diagnostic calculations."})


def grid():
    from inference import fit, window_nll

    hours = [0.5, 1, 2, 6, 12, 24]
    positions = {1: [0, 1], 2: [-1, 0, 1], 3: [-1, 0, 1, 2]}
    with experiment("M44-event-grid", "4.4,4.2", "Can a fixed time-grid interpolation method predict the minute residual pattern?",
                    inputs=[f"reports/final_validation/{DATA}", "data/ephemerides/de440s.bsp", f"data/profiles/{PROFILE}.yaml"],
                    frozen={"hours": hours, "evaluation": "Saka 1946, retrospective", "development": "Saka 1948",
                            "origin": "00:00 TT on a civil Julian date", "polynomial_nodes": positions,
                            "clock_model": "fit common minute-interval bias and scatter across five angular types per hypothesis on development"},
                    limitations=["Phase calculation uses the local DE440 3-hour spline cache for efficient grid evaluation.",
                                 "Only one preregistered grid origin and quadratic stencil tested."]):
        data = pd.read_parquet(OUT / DATA)
        f = data[data.element.isin(DEGREES) & data.computed_jd_tt.notna()].copy()
        de, _, aya = context()
        f["original"] = f["residual_s"]
        records = []
        for kind, df in f.groupby("element"):
            roots = df.computed_jd_utc.to_numpy()
            utc_at_tt = roots - df.computed_jd_tt.to_numpy()
            def angle(t):
                sun, moon, a = de.sun(t), de.moon(t), aya(t)
                return {"tithi": moon - sun, "karana": moon - sun, "nakshatra": moon - a, "yoga": moon + sun - 2 * a, "solar_ingress": sun - a}[kind]
            target = angle(roots)
            accel = (angle(roots + .05) + angle(roots - .05) - 2 * target) * 3600 / (86400 * .05) ** 2
            for h in hours:
                width = h / 24
                lower = 2451544.5 + np.floor((df.computed_jd_tt.to_numpy() - 2451544.5) / width) * width + utc_at_tt
                phase = (roots - lower) / width
                for order, knots in positions.items():
                    ys = np.array([angle(lower + k * width) - target for k in knots])
                    poly = np.linalg.inv(np.vander(knots, increasing=True)) @ ys
                    slope = poly[1:] * np.arange(1, len(poly))[:, None]
                    x = phase.copy()
                    for _ in range(4):
                        powers = x ** np.arange(len(poly))[:, None]
                        x -= (poly * powers).sum(axis=0) / (slope * powers[:-1]).sum(axis=0)
                    errors = (x - phase) * h * 3600
                    records.extend({"id": event.reference_id, "saka": event.saka, "element": kind, "hours": h,
                                    "polynomial_order": order, "interval_phase": p, "acceleration_arcsec_per_s2": ac,
                                    "interpolation_shift_s": e, "observed_baseline_residual_s": event.residual_s,
                                    "predicted_residual_s": e + event.residual_s} for event, p, ac, e in zip(df.itertuples(), phase, accel, errors))
        write_csv(I + "residual_vs_interval_phase.csv", records)
        models = [(0, 0, f.rename(columns={"original": "predicted_residual_s"}))]
        models.extend((h, n, d) for (h, n), d in pd.DataFrame(records).groupby(["hours", "polynomial_order"]))
        summary, tested = [], []
        for h, n, d in models:
            dev = d.loc[d.saka == 1948, "predicted_residual_s"].to_numpy()
            hold = d.loc[d.saka == 1946, "predicted_residual_s"].to_numpy()
            a = fit(dev)
            summary.append({"hours": h, "order": n, "n": len(dev), "nll_per_event": a["nll"] / len(dev),
                            "bias_s": a["bias_s"], "jitter_s": a["jitter_s"], "mae_s": np.abs(dev).mean()})
            tested.append({"hours": h, "order": n, "n": len(hold), "frozen_bias_s": a["bias_s"], "frozen_jitter_s": a["jitter_s"],
                           "nll_per_event": window_nll(hold, a["bias_s"], a["jitter_s"]) / len(hold), "mae_s": np.abs(hold).mean()})
        chosen = min(summary, key=lambda x: x["nll_per_event"])
        write_json(I + "candidate_manifest.json", {"development_selected": chosen, "source_year_roles": {"1948": "development", "1946": "retrospective evaluation"},
                   "node_positions_within_grid": positions})
        write_csv(I + "model_comparison.csv", summary)
        write_csv(I + "heldout_results.csv", tested)


if __name__ == "__main__":
    nirlon()
    grid()
