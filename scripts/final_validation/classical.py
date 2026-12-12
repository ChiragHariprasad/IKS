"""Row-level historical checks with source-fixed parameters and separate diagnostics."""
from __future__ import annotations

import subprocess
from fractions import Fraction

import numpy as np

from common import ROOT, experiment, sha, write_csv, write_json, write_text
from validate_arya_external import KKH_EPOCH_DAYS, KKH_EQUATIONS, KKH_EXAMPLE, KKH_EXAMPLE_DAYS, VAKYAS, vakya_residuals
from validate_classical_engine import IMD_SS, IMD_SS_JD, arcsec

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd, wrap_180

P = "classical/"
SOURCE = "tmp/pdfs/imd_1946_sanskrit.pdf"
SAURA = "saura_paksa_burgess_v1"


def degrees(sexagesimal):
    sign, deg, minute, second = sexagesimal
    return sign * 30 + deg + minute / 60 + second / 3600


def mean_elements(engine, profile):
    with experiment("C31-mean-elements", "3.1", "Which isolated arithmetic or time conventions can explain the mean Moon residual?",
                    inputs=[SOURCE, f"data/profiles/{SAURA}.yaml"],
                    frozen={"date_selected": "1946 Saka Chaitra 1, 21 March 2024 05:30 IST", "diagnostic_only": True},
                    hypotheses=["header year", "meridian and epoch", "mean local time", "daily motion rounding", "printed precision"],
                    tolerances={"printed_half_width_arcsec": 0.005}) as manifest:
        cmd = ["pdftotext", "-f", "206", "-l", "206", "-layout", str(ROOT / SOURCE), "-"]
        page = subprocess.check_output(cmd, encoding="utf-8")
        base = P + "imd_mean_elements/"
        manifest["source_extraction_command"] = cmd
        write_text(base + "source_page_extraction.txt", page)
        meridian = profile.epoch.reference_meridian_lon_deg.value
        write_json(base + "reference_values.json", {
            "pdf_sha256": sha(ROOT / SOURCE), "pdf_page": 206, "printed_page": 186,
            "printed_date_line": "21 March 2023, 05:30 IST",
            "date_in_note": "21 March 2024", "saka_header": "1946 (2024–25)",
            "meridian": "IST is printed. A model reference meridian is not specified on this page.",
            "convention": "Sūrya-siddhānta column before bīja corrections",
            "precision_arcsec": 0.01,
            "rows": {k: {"printed": (s + 6 if k.endswith("apogee") else s, d, m, z),
                         "normalized_deg": degrees((s, d, m, z))} for k, (s, d, m, z) in IMD_SS.items()},
        })
        e, c, m = profile.epoch, profile.constants, profile.manda
        period = c.civil_days_in_period.value
        epoch = Fraction(e.julian_date_epoch.value).limit_denominator(10**9)
        elapsed = Fraction(IMD_SS_JD) - epoch
        fields = {
            "sun": (e.initial_sun_deg.value, c.sun_revolutions.value, period),
            "moon": (e.initial_moon_deg.value, c.moon_revolutions.value, period),
            "sun_apogee": (m.sun_apogee_deg.value, m.sun_apogee_rev_per_kalpa.value, 1000 * period),
            "moon_apogee": (e.initial_moon_apogee_deg.value, c.moon_apogee_revolutions.value, period),
            "moon_node": (e.initial_moon_node_deg.value, c.moon_node_revolutions.value, period),
        }
        trace, offsets, rows, before_after = [], [], [], []
        for k, (initial, rev, days) in fields.items():
            speed = Fraction(360 * rev, days)
            target = degrees(IMD_SS[k])
            current = engine._mean_lon_deg(initial, rev, days, elapsed)
            error = arcsec(current, target)
            trace.append({"element": k, "initial_deg": initial, "revolutions": rev, "period_days": days,
                          "daily_motion_deg_per_day": str(speed), "unwrapped_deg": str(Fraction(str(initial)) + speed * elapsed),
                          "normalized_deg": current})
            offsets.append({"element": k, "residual_arcsec": error, "equivalent_elapsed_increase_s": -error * 24 / float(speed)})
            before_after.append({"element": k, "baseline_arcsec": error, "after_arcsec": error})
            hypotheses = {
                "source-fixed": current,
                "literal Gregorian year on date line": engine._mean_lon_deg(initial, rev, days, Fraction(gregorian_to_jd(2023, 3, 21)) - epoch),
                "relabel civil JD as Julian (13 days)": engine._mean_lon_deg(initial, rev, days, elapsed + 13),
                "Greenwich time-of-day epoch": engine._mean_lon_deg(initial, rev, days, Fraction(IMD_SS_JD - 588465.5)),
                "05:30 local mean time at profile meridian": engine._mean_lon_deg(initial, rev, days, elapsed + Fraction(str(82.5 - meridian)) / 360),
                "daily motion rounded to 0.01 arcsec": float((Fraction(str(initial)) + Fraction(str(round(float(speed) * 3600, 2))) / 3600 * elapsed) % 360),
                "longitude rounded to integer arcsec": round(current * 3600) / 3600,
            }
            rows.extend({"hypothesis": h, "element": k, "predicted_deg": v, "residual_arcsec": arcsec(v, target)} for h, v in hypotheses.items())
        write_json(base + "current_computation_trace.json", {"jd_utc": IMD_SS_JD, "engine_scale": "UT equivalent",
                   "civil_date_interpretation": "Gregorian modern date; source-defined Kali epoch in JD",
                   "epoch_source": e.julian_date_epoch.source_representation, "epoch_jd": str(epoch),
                   "reference_meridian_east_deg": meridian, "elapsed_days": str(elapsed),
                   "civil_days_per_mahayuga": period, "elements": trace})
        write_csv(base + "hypothesis_results.csv", rows)
        write_csv(base + "equivalent_time_offsets.csv", offsets)
        write_csv(base + "residuals_before_after.csv", before_after)
        write_text(base + "findings.md", """# Mean Moon discrepancy

The date line prints 21 March 2023. The edition header and note on the same page specify 2024. The computation uses 21 March 2024 at 05:30 IST. All five transcribed values were checked against printed page 186.

The source-fixed Moon residual is +8.6103 arcseconds. This corresponds to reducing elapsed time by about 15.7 seconds. The Sun and the other three elements imply different offsets. The isolated time and rounding alternatives are recorded in the hypothesis table. The source of the remaining discrepancy is unresolved. No source parameter was fitted or replaced.""")


def traditional_tables(engine, registry):
    files = [f"data/profiles/{x}.yaml" for x in ("arya_paksa_commentary_v1", "ardharatrike_paksa_v1", SAURA)]
    with experiment("C32-corrections", "3.2,3.5", "Which correction rows disagree, and how do supported sine methods affect them?",
                    inputs=files, frozen={"reference": "Sengupta 1934, I.16–17", "anomalies_deg": [15, 30, 45, 60, 75, 90]},
                    hypotheses=["profile sine", "continuous sine", "3438-unit tabular sine"], tolerances={"printed_half_width_arcmin": 0.5}):
        p = registry.get("ardharatrike_paksa_v1")
        q = p.manda
        refs, rows = [], []
        for body, printed in KKH_EQUATIONS.items():
            even, odd = (getattr(q, f"{body}_epicycle_{i}_deg").value for i in ("even", "odd"))
            for j, truth in enumerate(printed, 1):
                row = dict(body=body, anomaly_deg=j * 15, printed_arcmin=truth)
                refs.append(row)
                for method in ("continuous_trig", "rsine_24_table_3438"):
                    estimate = -60 * engine._manda_equation_deg(j * 15, 0.0, even, odd, q.correction_formula_type.value, method)
                    rows.append(row | dict(method=method, profile_method=method == q.sine_method.value, predicted_arcmin=estimate,
                                           residual_arcmin=estimate - truth, rounded_residual_arcmin=round(estimate) - truth,
                                           even_deg=even, odd_deg=odd, formula=q.correction_formula_type.value))
        original = [r for r in rows if r["profile_method"]]
        base = P + "khandakhadyaka/"
        write_csv(base + "reference_table.csv", refs)
        write_csv(base + "per_row_residuals.csv", original)
        write_csv(base + "algorithm_comparison.csv", rows)
        write_json(base + "mismatch_trace.json", {"outside_rounding": [r for r in original if abs(r["residual_arcmin"]) > 0.5],
                   "source": "Existing checked-in transcription of Sengupta; source table image unavailable in this experiment."})
        elapsed = Fraction(KKH_EPOCH_DAYS + KKH_EXAMPLE_DAYS)
        examples = []
        for k, text in KKH_EXAMPLE.items():
            estimate = engine._mean_lon_deg(getattr(p.epoch, f"initial_{k}_deg").value,
                                            getattr(p.constants, f"{k}_revolutions").value,
                                            p.constants.civil_days_in_period.value, elapsed)
            examples.append({"example": "Pṛthūdaka", "element": k, "printed_deg": degrees(text), "predicted_deg": estimate,
                             "elapsed_days": str(elapsed), "residual_angular_arcsec": arcsec(estimate, degrees(text))})
        p = registry.get(SAURA)
        daily = Fraction(360 * p.constants.sun_revolutions.value, p.constants.civil_days_in_period.value)
        t = Fraction(1811945) + Fraction(25 * 60 + 6, 3600) / daily
        sun = engine.compute_state(p, p.epoch.julian_date_epoch.value + float(t)).sun_sidereal_lon_deg
        examples.append({"example": "Burgess Washington", "element": "true Sun", "printed_deg": 258.25,
                         "predicted_deg": sun, "elapsed_days": str(t), "residual_angular_arcsec": arcsec(sun, 258.25)})
        write_csv(P + "worked_examples.csv", examples)

    with experiment("C33-vakyas", "3.3", "How do the source-fixed and one-parameter fitted Arya epicycles compare?",
                    inputs=files, frozen={"phase": "Moon and apogee coincide at day 0 and longitude 0", "grid_deg": [30.5, 32.5, 0.05]},
                    statistics="circular residuals, RMS-selected grid point; fitted observations are calibration"):
        p = registry.get("arya_paksa_commentary_v1")
        fixed = vakya_residuals(engine, p)
        scan = []
        fitted = p.model_copy(deep=True)
        for size in np.round(np.arange(30.5, 32.51, 0.05), 2):
            for field in ("moon_epicycle_even_deg", "moon_epicycle_odd_deg"):
                setattr(fitted.manda, field, getattr(fitted.manda, field).model_copy(update={"value": float(size)}))
            r = vakya_residuals(engine, fitted)
            scan.append((float(size), r, float(np.sqrt(np.mean(r ** 2)))))
        size, rfit, _ = min(scan, key=lambda x: x[2])
        base = P + "vararuci/"
        for label, values in (("source_fixed", fixed), ("exploratory_fit", rfit)):
            write_csv(base + label + "_results.csv", [
                {"day": d, "printed_deg": v, "predicted_deg": (v + r / 60) % 360, "circular_residual_arcmin": r}
                for (d, (s, deg, mi)), r in zip(VAKYAS.items(), values) for v in [degrees((s, deg, mi, 0))]])
        write_json(base + "parameter_manifest.json", {"phase_deg": 0, "epoch": "relative to apogee passage",
                   "elapsed_days": list(VAKYAS), "source_epicycle_deg": p.manda.moon_epicycle_even_deg.value,
                   "sine_method": p.manda.sine_method.value, "fit_epicycle_deg": size, "fit_role": "all 30 values used for calibration"})
        write_csv(base + "fit_grid.csv", [{"epicycle_deg": x, "rms_arcmin": v} for x, _, v in scan])
        write_json(base + "metrics.json", {k: {"n": len(r), "rms_arcmin": np.sqrt(np.mean(r ** 2)),
                                             "mae_arcmin": np.abs(r).mean(), "max_abs_arcmin": np.abs(r).max(),
                                             "mean_arcmin": r.mean(), "within_one_arcmin": int((np.abs(r) <= 1).sum()),
                                             "adjusted_parameters": i}
                                       for i, (k, r) in enumerate((("source_fixed", fixed), ("exploratory_fit", rfit)))})

    with experiment("C33-vakya-sensitivity", "3.3", "How sensitive are source-fixed vakya residuals to the initial anomaly and epoch?",
                    inputs=files, frozen={"phase_perturbations_deg": [-.25, -.1, 0, .1, .25],
                                         "elapsed_perturbations_days": [-.02, -.01, 0, .01, .02],
                                         "design": "one perturbation at a time; no fitting"}):
        p = registry.get("arya_paksa_commentary_v1")
        c, m, days = p.constants, p.manda, p.constants.civil_days_in_period.value
        rows = []
        for phase, time_shift in [(offset, 0) for offset in (-.25, -.1, 0, .1, .25)] + [(0, offset) for offset in (-.02, -.01, .01, .02)]:
            errors = []
            for day, (sign, deg, minute) in VAKYAS.items():
                elapsed = Fraction(day) + Fraction(str(time_shift))
                lunar_mean = engine._mean_lon_deg(phase, c.moon_revolutions.value, days, elapsed)
                apogee = engine._mean_lon_deg(0, c.moon_apogee_revolutions.value, days, elapsed)
                true = lunar_mean + engine._manda_equation_deg(lunar_mean, apogee, m.moon_epicycle_even_deg.value,
                               m.moon_epicycle_odd_deg.value, m.correction_formula_type.value, m.sine_method.value)
                errors.append(float(wrap_180(true - degrees((sign, deg, minute, 0)))) * 60)
            rows.append({"initial_lunar_phase_change_deg": phase, "elapsed_days_change": time_shift,
                         "mean_arcmin": np.mean(errors), "rms_arcmin": np.sqrt(np.mean(np.square(errors)))})
        write_csv(P + "vararuci/phase_and_epoch_sensitivity.csv", rows)


if __name__ == "__main__":
    reg = ProfileRegistry(ROOT / "data/profiles")
    sid = get_engine("siddhanta_exact", ROOT)
    mean_elements(sid, reg.get(SAURA))
    traditional_tables(sid, reg)
