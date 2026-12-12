"""Task 5.2: the false-alarm rate and power of the block-calibrated likelihood-ratio test itself.

Each simulated almanac uses the real event instants and dates, adds an offset and noise, and is rounded to the minute
before scoring. The whole procedure of statistics_gaps.py, with its refitted null, then runs on it.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from common import OUT, experiment, write_json
from scipy.signal import lfilter
from scipy.stats import beta, chi2
from statistics_gaps import BIAS, EVENTS, KINDS, blocks, day_tables, lr

SEED, SIMS, DRAWS, LENGTH, ALPHA = 202612131, 200, 500, 28, 0.05
NOISE = {"independent, sd 4 s": (0.0, 4.0), "shared AR(1) 0.8, sd 4 s, plus independent sd 1 s": (4.0, 1.0), "shared AR(1) 0.8, sd 8 s, plus independent sd 1 s": (8.0, 1.0)}
OFFSETS = {"null: -2.3 s for all": (-2.3, -2.3, -2.3), "observed 1948 size: -1.3, -0.4, -4.1 s": (-1.3, -0.4, -4.1)}


def one(job) -> tuple[float, float]:
    seed, (common_sd, own_sd), offsets, phases, days, n = job
    rng = np.random.default_rng(seed)
    shared = lfilter([0.6], [1, -0.8], rng.normal(size=n + 100))[100:] * common_sd
    series = []
    for b, phase, day in zip(offsets, phases, days):
        printed = 60 * np.rint((phase - b - shared[day] - rng.normal(0, own_sd, len(day))) / 60)
        series.append(phase - printed)  # computed minus printed, as in the real data
    tab, w1 = [day_tables(e, d, n) for e, d in zip(series, days)], [np.ones((1, n))] * 3
    obs = float(lr(tab, w1)[0])
    prof = [t.sum(0).min(1) for t in tab]
    centre = BIAS[np.sum(prof, 0).argmin()]
    null_tab = [day_tables(e - BIAS[p.argmin()] + centre, d, n) for e, d, p in zip(series, days, prof)]
    null = lr(null_tab, [blocks(n, LENGTH, rng, DRAWS)] * 3)
    return (1 + int((null >= obs).sum())) / (1 + DRAWS), float(chi2.sf(obs, 2))


def main() -> None:
    ev = pd.read_parquet(OUT / EVENTS)
    ev = ev[(ev.site == "IMD_Central_Station") & ev.residual_s.notna() & ev.element.isin(KINDS)]
    with experiment("S52-likelihood-ratio-size", "5.2", "How often does the block-calibrated test reject when one shared offset is true, and how often when the observed differences are true?",
                    inputs=[f"reports/final_validation/{EVENTS}"], seed=SEED, frozen={"simulated_almanacs_per_cell": SIMS, "draws": DRAWS, "block_days": LENGTH, "level": ALPHA, "noise": NOISE, "offsets": OFFSETS},
                    limitations=["The noise laws are assumed. The true dependence of IMD's errors is unknown."]):
        out = []
        with ProcessPoolExecutor(6) as ex:
            for year, df in ev[ev.saka.isin([1946, 1948])].groupby("saka"):
                index = {d: k for k, d in enumerate(sorted(df.date.unique()))}
                g = [df[df.element == k] for k in KINDS]
                phases, days = [((x.computed_jd_utc.to_numpy() * 1440) % 1) * 60 for x in g], [x.date.map(index).to_numpy() for x in g]
                for noise, sd in NOISE.items():
                    for name, offsets in OFFSETS.items():
                        p = np.array(list(ex.map(one, [([SEED, int(year), k], sd, offsets, phases, days, len(index)) for k in range(SIMS)], chunksize=5)))
                        k = (p <= ALPHA).sum(0)
                        ci = [[float(beta.ppf(0.025, x, SIMS - x + 1)) if x else 0.0, float(beta.ppf(0.975, x + 1, SIMS - x)) if x < SIMS else 1.0] for x in k]
                        out.append({"saka": int(year), "noise": noise, "offsets": name, "reject_block": k[0] / SIMS, "reject_block_ci95": ci[0], "reject_chi2": k[1] / SIMS, "reject_chi2_ci95": ci[1]})
                        print(out[-1], flush=True)
        write_json("statistics/dependence/likelihood_ratio_size.json", out)


if __name__ == "__main__":
    main()
