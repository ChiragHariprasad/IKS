"""Interval likelihood and civil-day block intervals for rebuilt residuals."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import log_ndtr
from scipy.stats import norm

from common import OUT, experiment, write_csv, write_json

DATA = "modern/residuals/all_events.parquet"
KINDS = ["tithi", "karana", "nakshatra", "yoga", "sunrise", "sunset"]
SEED, DRAWS = 20261212, 4000
LENGTHS = [7, 14, 28, 56]


def compatible_offset(e, half):
    return float(np.max(e - half)), float(np.min(e + half))


def window_nll(e, bias, jitter, half=30.0):
    """Stable normal interval mass, with a closed admissible interval at zero jitter."""
    d = np.asarray(e) - bias
    if jitter == 0:
        return 0.0 if np.all(np.abs(d) <= half) else math.inf
    if jitter < 0:
        raise ValueError("jitter must be nonnegative")
    # Reflect the positive tail before subtracting the CDFs in log space.
    hi = log_ndtr((half - np.abs(d)) / jitter)
    lo = log_ndtr((-half - np.abs(d)) / jitter)
    with np.errstate(divide="ignore", invalid="ignore"):
        ll = hi + np.log(-np.expm1(lo - hi))
    return float(-np.sum(ll))


def fit(e, half=30.0):
    lo, hi = compatible_offset(e, half)
    if lo <= hi:
        return {"bias_s": (lo + hi) / 2, "jitter_s": 0, "nll": 0, "identified_interval_s": [lo, hi], "runs": []}
    bound = (float(e.min() - half), float(e.max() + half))
    runs = []
    for sigma in (0.25, 2, 15, 40):
        res = minimize(lambda p: window_nll(e, p[0], np.exp(p[1]), half), [np.mean(e), np.log(sigma)],
                       method="L-BFGS-B", bounds=[bound, (np.log(0.001), np.log(600))])
        runs.append({"initial_jitter_s": sigma, "bias_s": float(res.x[0]), "jitter_s": float(np.exp(res.x[1])),
                     "nll": float(res.fun), "converged": bool(res.success), "iterations": int(res.nit), "message": str(res.message)})
    best = min((r for r in runs if r["converged"]), key=lambda r: r["nll"], default=min(runs, key=lambda r: r["nll"]))
    return best | {"runs": runs, "bounds": {"bias_s": bound, "jitter_s": [0.001, 600]}}


def test_likelihood():
    rows = []
    for e, b, s in ((10, 1, 15), (-18, 2, 4), (70, 0, 25), (37, -3, 1)):
        a, z = (e - b - 30) / s, (e - b + 30) / s
        expected = -np.log(norm.sf(a) - norm.sf(z)) if a > 0 else -np.log(norm.cdf(z) - norm.cdf(a))
        got = window_nll([e], b, s)
        rows.append({"residual_s": e, "bias_s": b, "jitter_s": s, "reference_nll": expected,
                     "observed_nll": got, "passes": bool(np.isclose(got, expected, atol=1e-12))})
    rows.append({"residual_s": 1000, "bias_s": 0, "jitter_s": 1, "observed_nll": window_nll([1000], 0, 1),
                 "passes": math.isfinite(window_nll([1000], 0, 1)), "reference_nll": "finite far-tail expectation"})
    zero = []
    for e in ([0, 5], [-30, 30], [0, 61]):
        lo, hi = compatible_offset(np.asarray(e), 30)
        z = window_nll(e, (lo + hi) / 2, 0)
        zero.append({"residuals_s": e, "feasible_lower_s": lo, "feasible_upper_s": hi, "nll": str(z),
                     "passes": (z == 0 if lo <= hi else math.isinf(z))})
    write_csv("statistics/likelihood/unit_test_results.csv", rows)
    write_csv("statistics/likelihood/zero_jitter_cases.csv", zero)
    assert all(r["passes"] for r in [*rows, *zero])


def main():
    with experiment("S51-52-inference", "5.1,5.2,5.3", "What do the timing residuals imply under minute censoring and civil-day dependence?",
                    inputs=[f"reports/final_validation/{DATA}"], seed=SEED,
                    frozen={"draws_per_year_per_length": DRAWS, "block_days": LENGTHS, "primary_days": 28, "original_family_size": 8},
                    statistics="Normal interval likelihood with separate zero-jitter case; circular civil-day block bootstrap of signed mean differences",
                    limitations=["Bootstrap estimates are signed mean residuals, not interval-likelihood MLE confidence intervals.",
                                 "The likelihood ratio is exploratory and is left without a p-value."]) as m:
        test_likelihood()
        src = pd.read_parquet(OUT / DATA)
        if "site" in src:
            src = src[src["site"] == "IMD_Central_Station"]
        src = src[src["element"].isin(KINDS) & src["residual_s"].notna()]
        fits, intervals, autocorr, comparisons, clock = {}, [], [], [], []
        for year, df in src.groupby("saka"):
            groups = {kind: sub.residual_s.to_numpy() for kind, sub in df.groupby("element")}
            event = df[df["element"].isin(KINDS[:4])]
            shared = fit(event.residual_s.to_numpy())
            models = {kind: fit(e) for kind, e in groups.items()}
            separate = sum(models[k]["nll"] for k in KINDS[:4])
            fits[int(year)] = {"shared_four_events": shared, "separate": models, "separate_nll": separate,
                               "twice_log_likelihood_gain_with_extra_bias_and_jitter": 2 * (shared["nll"] - separate)}
            days = pd.date_range(df.date.min(), df.date.max()).strftime("%Y-%m-%d")
            sums = df.pivot_table(index="date", columns="element", values="residual_s", aggfunc="sum").reindex(index=days, columns=KINDS).fillna(0)
            counts = df.pivot_table(index="date", columns="element", values="residual_s", aggfunc="count").reindex(index=days, columns=KINDS).fillna(0)
            for k in KINDS:
                daily = (sums[k] / counts[k]).to_numpy()
                for lag in range(1, 57):
                    a, b = daily[:-lag], daily[lag:]
                    good = np.isfinite(a) & np.isfinite(b)
                    autocorr.append({"saka": year, "element": k, "lag_days": lag, "n_pairs": int(good.sum()),
                                     "autocorrelation": float(np.corrcoef(a[good], b[good])[0, 1]) if good.sum() > 2 else None})
            estimates = [groups[k].mean() for k in KINDS] + [event.residual_s.mean(), groups["yoga"].mean() - groups["tithi"].mean()]
            for length in LENGTHS:
                rng = np.random.default_rng(SEED)
                starts = rng.integers(0, len(days), size=(DRAWS, math.ceil(len(days) / length)))
                ix = ((starts[..., None] + np.arange(length)) % len(days)).reshape(DRAWS, -1)[:, :len(days)]
                a, b = sums.to_numpy()[ix].sum(axis=1), counts.to_numpy()[ix].sum(axis=1)
                means = a / b
                boot = np.column_stack([means, a[:, :4].sum(axis=1) / b[:, :4].sum(axis=1), means[:, 3] - means[:, 0]])
                for j, k in enumerate(KINDS + ["shared_event", "yoga_minus_tithi"]):
                    limits = np.quantile(boot[:, j], [0.05 / 16, 0.025, 0.975, 1 - 0.05 / 16])
                    half = np.quantile(boot[:DRAWS // 2, j], [0.025, 0.975])
                    intervals.append({"saka": year, "estimand": k, "block_days": length, "draws": DRAWS, "estimate_s": estimates[j],
                                      "lo_95_s": limits[1], "hi_95_s": limits[2], "lo_bonferroni_8_s": limits[0], "hi_bonferroni_8_s": limits[3],
                                      "max_endpoint_change_2000_to_4000_s": np.max(np.abs(limits[1:3] - half))})
            for kind, values in groups.items():
                for name, low, high in (("nearest", -30, 30), ("floor", 0, 60), ("ceiling", -60, 0)):
                    clock.append({"saka": year, "element": kind, "rounding": name, "min_residual_s": low, "max_residual_s": high,
                                  "n": len(values), "n_outside": int(((values < low) | (values > high)).sum())})
        for year, results in fits.items():
            comparisons.append({"saka": year, "estimate": "shared vs separate", "LR_statistic_exploratory":
                                results["twice_log_likelihood_gain_with_extra_bias_and_jitter"], "dependence_adjusted_p": None,
                                "reason": "Null-calibrated resampling of the censored likelihood has not been established."})
        write_json("statistics/likelihood/optimizer_diagnostics.json", fits)
        write_json("statistics/dependence/likelihood_ratio_results.json", comparisons)
        write_csv("statistics/dependence/original_vs_adjusted_inference.csv", comparisons)
        write_csv("statistics/dependence/autocorrelation.csv", autocorr)
        write_csv("statistics/dependence/block_bootstrap_results.csv", [r for r in intervals if r["block_days"] == 28])
        write_csv("statistics/dependence/block_length_sensitivity.csv", intervals)
        write_json("statistics/dependence/bootstrap_manifest.json", {"seed": SEED, "draws": DRAWS, "lengths": LENGTHS,
                   "unit": "complete calendar day, preserving cross-element and within-day correlations", "year_strata": sorted(fits)})
        write_csv("modern/clock_offset/rounding_model_comparison.csv", clock)
        write_json("modern/clock_offset/parameter_estimates.json", fits)
        df = src[src["computed_jd_utc"].notna()]
        write_csv("modern/clock_offset/time_conversion_trace.csv", df[["reference_id", "computed_jd_tt", "computed_jd_ut1",
                   "computed_jd_utc", "computed_ist", "delta_t_s", "dut1_s", "time_scale_provenance"]].to_dict("records"))
        write_csv("modern/clock_offset/per_element_residuals.csv", src[["reference_id", "saka", "date", "element", "residual_s"]].to_dict("records"))


if __name__ == "__main__":
    main()
