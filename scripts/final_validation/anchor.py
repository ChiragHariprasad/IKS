"""Separate anchor partitions and propagate angular perturbations to exact roots."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from common import OUT, ROOT, experiment, write_csv, write_json
from analyze_residual_mechanisms import MONTH_STARTS_1946, printed_ayanamsas
from residuals import S46

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import jd_to_ist_iso, wrap_180

MODELS = ("imd_pac_variable_ayanamsa_de440_v1", "modern_iau2006_consistent_v1")
D = "modern/anchor/"
Y = "modern/yoga/"


def intersect(rows):
    if not rows:
        return None
    lo = max(r["center_arcsec"] - .5 for r in rows)
    hi = min(r["center_arcsec"] + .5 for r in rows)
    return {"n": len(rows), "lower_arcsec": lo, "upper_arcsec": hi, "feasible": lo <= hi}


def partitions(reg):
    html = sorted((ROOT / "data/external_manifests/imd_1948se_raw").glob("*.html"))
    sources = {f.stem: f for f in html}
    files = [S46, *[p.relative_to(ROOT).as_posix() for p in html], *[f"data/profiles/{p}.yaml" for p in MODELS]]
    with experiment("M47-anchor-split", "4.7", "Which anchor constraints follow from each printed edition separately?",
                    inputs=files, roles={S46: "previously examined Saka 1946", "1948 HTML": "development"},
                    frozen={"printed_half_width_arcsec": .5, "invalid_seconds_rule": "exclude seconds component >= 60 from primary, include literal carry diagnostically"}):
        rows = []
        for pid in MODELS:
            profile = reg.get(pid)
            for i, (label, j, printed) in enumerate(printed_ayanamsas()):
                early = i < len(MONTH_STARTS_1946)
                src = S46 if early else sources[label].relative_to(ROOT).as_posix()
                literal = printed
                if not early and not np.isfinite(literal):
                    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sources[label].read_text(encoding="utf-8")))
                    match = re.search(r"Ayanamsa \(1st \w+\): (\d+)° ?(\d+)′ ?(\d+)″", text)
                    literal = int(match[1]) + int(match[2]) / 60 + int(match[3]) / 3600
                center = (literal - ayanamsa_deg(profile, j, scale="TT")) * 3600
                rows.append({"profile": pid, "saka": 1946 if early else 1948, "label": label, "date_tt": label if early else jd_to_ist_iso(j)[:10],
                             "source": src, "sample_jd_tt": j, "parsed_degrees": printed, "literal_degrees_with_carry": literal,
                             "center_arcsec": center, "row_interval_lower_arcsec": center - .5, "row_interval_upper_arcsec": center + .5,
                             "included": bool(np.isfinite(printed)), "reason": "" if np.isfinite(printed) else "seconds component is 60"})
        write_csv(D + "printed_observations.csv", rows)
        combos, sensitivity = {}, []
        for name, roles in (("development", {1948}), ("heldout", {1946}), ("combined_retrospective", {1946, 1948})):
            for_profile = {}
            for pid in MODELS:
                rs = [r for r in rows if r["profile"] == pid and r["saka"] in roles]
                use = [r for r in rs if r["included"]]
                for_profile[pid] = intersect(use)
                sensitivity.append({"partition": name, "profile": pid, "change": "include literal malformed value", **intersect(rs)})
                sensitivity.extend({"partition": name, "profile": pid, "change": "omit " + row["label"],
                                    **intersect([r for r in use if r is not row])} for row in use)
            combos[name] = for_profile
            write_json(D + name + "_interval.json", for_profile)
        write_csv(D + "exclusion_sensitivity.csv", sensitivity)
        return combos


def timing(reg, combos):
    data = "modern/residuals/all_events.parquet"
    interval = combos["combined_retrospective"][MODELS[0]]
    anchor = (interval["lower_arcsec"] + interval["upper_arcsec"]) / 2
    lunar = .233
    cases = {"baseline": (0.0, 0.0), "anchor_only": (anchor, 0.0), "lunar_only": (0.0, lunar), "combined": (anchor, lunar)}
    multipliers = {"tithi": (0, 1, 12), "karana": (0, 1, 6), "nakshatra": (-1, 1, 360 / 27),
                   "yoga": (-2, 1, 360 / 27), "solar_ingress": (-1, 0, 30)}
    with experiment("M45-yoga-anchor", "4.5", "How much of the Yoga–Tithi timing contrast follows from anchor or lunar differences?",
                    inputs=[f"reports/final_validation/{data}", f"reports/final_validation/{D}combined_retrospective_interval.json",
                            "data/ephemerides/de440s.bsp", f"data/profiles/{MODELS[0]}.yaml"],
                    roles={"anchor": "combined retrospective diagnostic, not calibration holdout"},
                    frozen={"perturbations_arcsec": cases, "root_cases": "earliest 24 matched rows per element per year", "bracket_s": [-10, 10]},
                    tolerances={"split_root_xtol_s": 1e-5}) as m:
        f = pd.read_parquet(OUT / data)
        f = f[f["element"].isin(multipliers) & f["computed_jd_utc"].notna()].sort_values(["saka", "date", "ordinal"])
        sample = set(f.groupby(["saka", "element"]).head(24).reference_id)
        eng, prof = get_engine("skyfield_de440s", ROOT), reg.get(MODELS[0])
        first, exact = [], []
        for r in f.itertuples(index=False):
            am, lm, step = multipliers[r.element]
            t = r.computed_jd_utc
            target = r.event_index * step
            def base(s):
                st = eng.compute_state(prof, t + s / 86400)
                angle = {"tithi": st.elongation_deg, "karana": st.elongation_deg, "nakshatra": st.moon_sidereal_lon_deg,
                         "yoga": st.yoga_sum_deg, "solar_ingress": st.sun_sidereal_lon_deg}[r.element]
                return float(wrap_180(angle - target)) * 3600
            initial = brentq(base, -10, 10, xtol=1e-5) if r.reference_id in sample else None
            for name, (a, l) in cases.items():
                delta = am * a + lm * l
                pred = -delta / r.local_angular_speed_arcsec_s
                row = {"reference_id": r.reference_id, "saka": r.saka, "element": r.element, "scenario": name,
                       "angle_change_arcsec": delta, "first_order_s": pred, "published_residual_baseline_s": r.residual_s,
                       "published_residual_linearized_s": r.residual_s + pred}
                first.append(row)
                if initial is not None:
                    shifted = brentq(lambda s: base(s) + delta, -10, 10, xtol=1e-5)
                    exact.append(row | {"unperturbed_root_jd_utc": t + initial / 86400,
                                        "perturbed_root_jd_utc": t + shifted / 86400,
                                        "recomputed_displacement_s": shifted - initial, "linearization_error_s": shifted - initial - pred})
        write_csv(Y + "first_order_predictions.csv", first)
        write_csv(Y + "recomputed_roots.csv", exact)
        write_json(Y + "perturbation_manifest.json", {"cases_arcsec": cases, "correction_sign": "perturbations added to model longitudes",
                   "lunar_source": "The previously measured Moon minus Sun differential is approximately −0.233 arcsec; this experiment applies its opposite to lunar longitude alone.",
                   "interpretation": "Common ayanamsa cancels exactly in elongation and enters Yoga twice."})
        summary = []
        for (year, name), group in pd.DataFrame(first).groupby(["saka", "scenario"]):
            avg = group.groupby("element").published_residual_linearized_s.mean()
            summary.append({"saka": year, "scenario": name, "yoga_minus_tithi_s": avg["yoga"] - avg["tithi"]})
        write_json(Y + "offset_decomposition.json", {"contrast": summary, "n_exact_rows": len(exact),
                   "max_abs_linearization_error_s": max(abs(r["linearization_error_s"]) for r in exact)})


if __name__ == "__main__":
    registry = ProfileRegistry(ROOT / "data/profiles")
    timing(registry, partitions(registry))
