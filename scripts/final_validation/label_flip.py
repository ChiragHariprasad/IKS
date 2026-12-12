"""Retrospective label-flip probability, with matched-TT sensitivity."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline

from common import OUT, experiment, write_csv, write_json
from faultlib import context

from beyond_panchanga.astronomy.astro_engine import AstronomyEngineAdapter
from beyond_panchanga.time.scales import gregorian_to_jd, utc_to_tt_jd

SEED, N = 20261212, 2_000_000
D = "uncertainty/label_flip/"


def scores(p, y):
    n = len(p)
    return {"n": n, "observed": int(y.sum()), "expected": float(p.sum()), "observed_rate": float(y.mean()) if n else None,
            "mean_probability": float(p.mean()) if n else None, "brier": float(np.mean((p - y) ** 2)) if n else None}


def panels(frame):
    import matplotlib.pyplot as plt

    target = OUT / D / "plots"
    target.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5, 5), layout="constrained")
    ax.plot([0, 1], [0, 1], linestyle="--", color="0.6")
    for scheme, fs in frame.groupby("scheme"):
        ax.plot(fs["mean_probability"], fs["observed_rate"], marker="o", label=scheme)
    ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Mean predicted flip probability", ylabel="Observed flip rate",
           title="Calibration among instants with nonzero risk")
    ax.legend()
    fig.savefig(target / "reliability.png", dpi=160)
    plt.close(fig)


def main():
    inputs = ["data/ephemerides/de440s.bsp", "data/profiles/modern_de440_sayana_v1.yaml"]
    with experiment("U91-label-risk", "9.1", "How is the empirical label-flip risk calibrated, and how sensitive is it to matching terrestrial time?",
                    inputs=inputs, seed=SEED, frozen={"development_samples": 20000, "evaluation_samples": N,
                        "primary": "native adapter clocks", "sensitivity": "AE sampled at equivalent DE440 TT", "adaptive_bins": 5},
                    roles={"Saka 1948": "error distribution development", "Saka 1946": "retrospective evaluation"},
                    statistics="Empirical tails, Brier score, equal-count risky-subset reliability bins",
                    limitations=["Disagreement is agreement between calculations. Matched TT is an interpolated time-alignment sensitivity, not an independently fitted calibration."]) as m:
        de, ae, _ = context()
        start = gregorian_to_jd(2024, 3, 21)
        dev = gregorian_to_jd(2026, 3, 22) + np.linspace(0, 365, 20000)
        t = start + np.random.default_rng(SEED).uniform(0, 365, N)
        wrap = lambda x: (x + 180) % 360 - 180
        el = lambda e, j: e.moon(j) - e.sun(j)
        knots = np.arange(start - 1, dev[-1] + 2, 1)
        native = [AstronomyEngineAdapter._astro_time(float(j)) for j in knots]
        shift_days = CubicSpline(knots, np.array([utc_to_tt_jd(float(j)) - float(j) for j in knots])
                                 - np.array([x.tt - x.ut for x in native]))
        rows = {"utc_jd": t}
        base = el(de, t) % 360
        to_prev, to_next = base % 12, 12 - base % 12
        rows.update(de440_elongation_deg=base, to_previous_deg=to_prev, to_next_deg=to_next)
        metrics, bins, sensitivity = {}, [], []
        for k, extra in (("native", 0), ("matched_tt", shift_days)):
            shift = lambda x: extra(x) if callable(extra) else extra
            delta_dev = wrap(el(ae, dev + shift(dev)) - el(de, dev))
            alt = el(ae, t + shift(t)) % 360
            delta_eval = wrap(alt - base)
            delta = np.sort(delta_dev)
            p = 1 - np.searchsorted(delta, to_next, side="left") / len(delta) + np.searchsorted(delta, -to_prev, side="right") / len(delta)
            y = np.floor(base / 12) != np.floor(alt / 12)
            flagged = p > 0
            tp, fp, fn = int((flagged & y).sum()), int((flagged & ~y).sum()), int((~flagged & y).sum())
            metrics[k] = {"all": scores(p, y), "risky": scores(p[flagged], y[flagged]), "true_positives": tp,
                          "false_positive_risk_assignments": fp, "false_negatives": fn,
                          "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None}
            for band, ix in enumerate(np.array_split(np.flatnonzero(flagged)[np.argsort(p[flagged], kind="stable")], 5), 1):
                if len(ix):
                    bins.append({"scheme": k, "band": band, "min_probability": p[ix].min(), "max_probability": p[ix].max(), **scores(p[ix], y[ix])})
            rows.update({f"{k}_probability": p, f"{k}_observed_flip": y, f"{k}_engine_delta_arcsec": delta_eval * 3600})
            for split, times, deltas in (("development", dev, delta_dev), ("evaluation", t, delta_eval)):
                sensitivity.append({"scheme": k, "period": split, "engine_delta_rms_arcsec": np.sqrt(np.mean(deltas ** 2)) * 3600,
                                    "clock_alignment_mean_s": np.mean(shift(times)) * 86400})
        target = OUT / D / "raw_predictions.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_parquet(target, index=False)
        write_csv(D + "calibration_bins.csv", bins)
        write_json(D + "calibration_metrics.json", metrics)
        write_csv(D + "delta_t_sensitivity.csv", sensitivity)
        panels(pd.DataFrame(bins))
        m["outputs"] = [D + x for x in ("raw_predictions.parquet", "calibration_bins.csv", "calibration_metrics.json", "delta_t_sensitivity.csv", "plots/reliability.png")]


if __name__ == "__main__":
    main()
