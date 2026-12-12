"""Tasks 4.6, 5.2, 5.3: the parts inference.py and longitude_dependence.py leave open.

* a null distribution for the likelihood-ratio test of one shared clock offset, from 28-day blocks
* four models of the lunar residual with dependence-aware intervals and held-out blocks
* one row for each printed ending that lies more than 30 s from the computed one
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from common import OUT, experiment, read_json, write_csv, write_json
from scipy.special import ndtr
from scipy.stats import chi2

SEED, DRAWS, LENGTHS = 20261213, 4000, [7, 14, 28, 56]
KINDS = ["tithi", "nakshatra", "yoga"]  # the three series of the original test; karana endings repeat the tithi ones
EVENTS = "modern/residuals/all_events.parquet"
NIRLON = "modern/nirlon/daily_angular_residuals.csv"
CHECK46 = "modern/nirlon/saka1946_longitude_checks.csv"
BIAS, JIT = np.arange(-9, 4.0001, 0.1), np.exp(np.linspace(-3, 3, 31))  # the original search region


def blocks(n: int, length: int, rng, draws=DRAWS) -> np.ndarray:
    """How often each day occurs in each circular block sample: draws x n."""
    starts = rng.integers(0, n, (draws, math.ceil(n / length)))
    ix = ((starts[..., None] + np.arange(length)) % n).reshape(draws, -1)[:, :n]
    out = np.zeros((draws, n))
    np.add.at(out, (np.repeat(np.arange(draws), n), ix.ravel()), 1)
    return out


def day_tables(e: np.ndarray, day: np.ndarray, n: int) -> np.ndarray:
    """Negative log probability of each day's printed minutes on the bias x jitter grid: days x bias x jitter."""
    z = e[:, None, None] - BIAS[None, :, None]
    p = np.clip(ndtr((z + 30) / JIT) - ndtr((z - 30) / JIT), 1e-300, None)
    out = np.zeros((n, len(BIAS), len(JIT)))
    np.add.at(out, day, -np.log(p))
    return out


def lr(tables: list[np.ndarray], weights: list[np.ndarray]) -> np.ndarray:
    """2 (NLL of one shared bias - NLL of one bias per series), each series with its own jitter."""
    prof = [np.tensordot(w, t, (1, 0)).min(axis=2) for t, w in zip(tables, weights)]
    return 2 * (np.sum(prof, axis=0).min(axis=1) - np.sum([p.min(axis=1) for p in prof], axis=0))


def likelihood_ratio(ev: pd.DataFrame) -> list[dict]:
    rows, data = [], {}
    for year, df in ev.groupby("saka"):
        days = {d: k for k, d in enumerate(sorted(df.date.unique()))}
        data[year] = (len(days), {k: (g.residual_s.to_numpy(), g.date.map(days).to_numpy()) for k, g in df.groupby("element")})
    for years in ([1946], [1948], [1946, 1948]):
        tab, centred, biases = [], [], {}
        one = []
        for y in years:
            n, s = data[y]
            for k in KINDS:
                t = day_tables(*s[k], n)
                tab.append(t)
                one.append(np.ones((1, n)))
                biases[f"{y} {k}"] = float(BIAS[t.sum(axis=0).min(axis=1).argmin()])
        obs = float(lr(tab, one)[0])
        shared = float(BIAS[np.sum([t.sum(axis=0).min(axis=1) for t in tab], axis=0).argmin()])
        for y in years:  # impose the null: every series is moved to the shared bias
            n, s = data[y]
            centred += [day_tables(s[k][0] - biases[f"{y} {k}"] + shared, s[k][1], n) for k in KINDS]
        df = len(tab) - 1
        for length in LENGTHS:
            rng = np.random.default_rng(SEED + length)
            null = []
            for _ in range(DRAWS // 500):
                w = {y: blocks(data[y][0], length, rng, 500) for y in years}  # years are resampled separately
                null.append(lr(centred, [w[y] for y in years for _ in KINDS]))
            null = np.concatenate(null)
            p = (1 + int((null >= obs).sum())) / (1 + len(null))
            rows.append({"years": "+".join(map(str, years)), "block_days": length, "draws": len(null), "lr": obs, "degrees_of_freedom": df, "p_chi2_independent": float(chi2.sf(obs, df)), "p_block_bootstrap": p, "p_block_bonferroni_8": min(1.0, 8 * p),
                         "null_mean": float(null.mean()), "null_95_percentile": float(np.quantile(null, 0.95)), "chi2_95_percentile": float(chi2.ppf(0.95, df)), "shared_bias_s": shared, "separate_bias_s": biases})
            print(rows[-1]["years"], length, f"LR {obs:.2f} chi2 p {rows[-1]['p_chi2_independent']:.4f} block p {p:.4f} null mean {null.mean():.2f}", flush=True)
    return rows


MODELS = {"constant bias": lambda v: np.column_stack([np.ones_like(v)]), "time shift (proportional to speed)": lambda v: np.column_stack([v]), "bias and speed": lambda v: np.column_stack([np.ones_like(v), v])}


def lunar_models(anchor: float) -> tuple[list[dict], list[dict]]:
    sets = {"Nirlon 0.0001 arcsec, 2025-12-29 on": pd.read_csv(OUT / NIRLON), "Saka 1946, 1 arcsec": pd.read_csv(OUT / CHECK46)}
    fits, held = [], []
    for name, f in sets.items():
        f = f.sort_values("gregorian_date")
        n, v, raw = len(f), f.lunar_speed_arcsec_s.to_numpy(), f.moon_residual_arcsec.to_numpy()
        for sample, good in (("all", np.ones(n, bool)), ("without |residual| > 5 arcsec", np.abs(raw) <= 5)):
            if sample != "all" and good.all():
                continue
            for corr, y in (("before anchor", raw), ("after anchor", raw - anchor)):
                fold = (np.arange(n) // 28) % 4
                for model, design in MODELS.items():
                    X = design(v)
                    solve = lambda w: np.linalg.lstsq(X * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
                    b = solve(good.astype(float))
                    r = (y - X @ b)[good]
                    row = {"data": name, "sample": sample, "anchor": corr, "model": model, "n": int(good.sum()), "rms_arcsec": float(np.sqrt(np.mean(r**2))), "aic": float(len(r) * np.log(np.mean(r**2)) + 2 * len(b)), "lag1_residual_autocorrelation": float(np.corrcoef(r[:-1], r[1:])[0, 1]), "lag27_residual_autocorrelation": float(np.corrcoef(r[:-27], r[27:])[0, 1])}
                    names = {"constant bias": ["intercept_arcsec"], "time shift (proportional to speed)": ["time_shift_s"], "bias and speed": ["intercept_arcsec", "slope_s"]}[model]
                    for length in LENGTHS[1:]:
                        w = blocks(n, length, np.random.default_rng(SEED + length), 2000) * good
                        A = np.einsum("dn,ni,nj->dij", w, X, X)
                        boot = np.linalg.solve(A, np.einsum("dn,ni,n->di", w, X, y)[..., None])[..., 0]
                        for j, p in enumerate(names):
                            row[p] = float(b[j])
                            row[f"{p}_ci95_{length}d"] = [float(q) for q in np.quantile(boot[:, j], [0.025, 0.975])]
                    fits.append(row)
                    err = np.concatenate([(y - X @ solve((good & (fold != k)).astype(float)))[good & (fold == k)] for k in range(4)])
                    held.append({"data": name, "sample": sample, "anchor": corr, "model": model, "folds": "four interleaved sets of 28-day blocks", "heldout_rms_arcsec": float(np.sqrt(np.mean(err**2))), "heldout_mean_arcsec": float(err.mean())})
    return fits, held


def tails(ev: pd.DataFrame, dev_shift: float, anchor: float, lunar: float) -> tuple[list[dict], dict]:
    """delta t = -(delta angle) / rate, with the model angle minus the reference angle as delta angle."""
    coef = {"tithi": (1, 0), "karana": (1, 0), "nakshatra": (1, 1), "yoga": (1, 2)}
    d = ev.copy()
    vs, vm = d.solar_speed_arcsec_s, d.lunar_speed_arcsec_s
    rate = np.select([d.element.isin(["tithi", "karana"]), d.element == "nakshatra"], [vm - vs, vm], vm + vs)
    moon, aya = (np.array([coef[k][j] for k in d.element]) for j in (0, 1))
    # The anchor correction raises the printed ayanamsa, so the sidereal angle falls by aya * anchor.
    d["angular_shift_s"] = -(moon * lunar + aya * anchor) / rate
    d["r_shared_offset"] = d.residual_s - dev_shift
    d["r_angular_model"] = d.residual_s - d.angular_shift_s
    d["r_combined"] = d.r_angular_model - (dev_shift if dev_shift else 0)
    out = d[d.residual_s.abs() > 30]
    cols = {"before adjustment": "residual_s", "shared offset": "r_shared_offset", "angular model": "r_angular_model", "combined": "r_combined"}
    counts = {str(y): {name: {"outside_30s": int((g[c].abs() > 30).sum()), "n": len(g), "max_abs_s": float(g[c].abs().max()), "by_element": {k: int((h[c].abs() > 30).sum()) for k, h in g.groupby("element")}} for name, c in cols.items()} for y, g in d.groupby("saka")}
    rows = [{"saka": r.saka, "date": r.date, "element": r.element, "reference_id": r.reference_id, "computed_ist": r.computed_ist, "residual_s": r.residual_s, "beyond_window_s": abs(r.residual_s) - 30, "lunar_speed_arcsec_s": r.lunar_speed_arcsec_s, "angular_rate_arcsec_s": rate[i],
             "excess_as_angle_arcsec": (abs(r.residual_s) - 30) * rate[i], "after_shared_offset_s": r.r_shared_offset, "after_angular_model_s": r.r_angular_model, "after_combined_s": r.r_combined, "explained_by": [n for n, c in list(cols.items())[1:] if abs(r[c]) <= 30] or "unexplained"}
            for i, r in zip([d.index.get_loc(j) for j in out.index], (x for _, x in out.iterrows()))]
    return rows, counts


def main() -> None:
    ev = pd.read_parquet(OUT / EVENTS)
    ev = ev[(ev.site == "IMD_Central_Station") & ev.residual_s.notna() & ev.saka.isin([1946, 1948])].reset_index(drop=True)
    with experiment("S52-likelihood-ratio", "5.2,5.3,4.6", "Do element-specific clock offsets survive a block-calibrated null, what describes the lunar residual, and which endings stay outside the printed minute?",
                    inputs=[f"reports/final_validation/{f}" for f in (EVENTS, NIRLON, CHECK46)], roles={"Saka 1948": "development", "Saka 1946": "already examined, retrospective"}, seed=SEED,
                    frozen={"draws": DRAWS, "block_days": LENGTHS, "primary_block_days": 28, "bias_grid_s": [-9, 4, 0.1], "jitter_grid_s": [float(JIT[0]), float(JIT[-1]), len(JIT)], "lunar_offset_arcsec": -0.233},
                    statistics="Null imposed by moving each series to the shared bias; circular blocks of whole days; years resampled separately; Bonferroni over the original eight hypotheses"):
        sel = ev[ev.element.isin(KINDS)]
        res = likelihood_ratio(sel)
        write_json("statistics/dependence/likelihood_ratio_results.json", res)
        a = read_json("modern/anchor/development_interval.json")["imd_pac_variable_ayanamsa_de440_v1"]
        anchor = (a["lower_arcsec"] + a["upper_arcsec"]) / 2
        fits, held = lunar_models(anchor)
        write_csv("modern/nirlon/lunar_residual_models.csv", fits)
        write_csv("modern/nirlon/lunar_model_heldout_blocks.csv", held)
        for r in fits:
            print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if "14d" not in k and "56d" not in k and k != "sample"})
        dev = next(r["shared_bias_s"] for r in res if r["years"] == "1948")
        rows, counts = tails(ev[ev.element.isin([*KINDS, "karana"])].reset_index(drop=True), dev, anchor, -0.233)
        write_csv("modern/residuals/endings_outside_rounding.csv", rows)
        write_json("modern/residuals/endings_outside_rounding_summary.json", {"shared_offset_from_saka_1948_s": dev, "anchor_arcsec_from_saka_1948": anchor, "lunar_arcsec": -0.233, "counts": counts})
        for y, c in counts.items():
            print(y, {k: (v["outside_30s"], v["n"], round(v["max_abs_s"], 1)) for k, v in c.items()})


if __name__ == "__main__":
    main()
