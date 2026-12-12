"""Exploratory circular-block sensitivity for E1 first-ending residuals."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/raw/EXP-E1-SOURCE-CONFORMANCE/events.parquet"
DESTINATION = ROOT / "results/processed/e1_block_bootstrap_sensitivity.json"


def block_bootstrap_mae(values: np.ndarray, block_days: int, draws: int = 2000, seed: int = 20261204) -> dict:
    """Resample contiguous civil days, retaining missing days in the sampled blocks."""
    values = np.asarray(values, dtype=float)
    n = len(values)
    if n == 0 or not 1 <= block_days <= n or draws < 1 or not np.isfinite(values).any() or np.isinf(values).any():
        raise ValueError("Need finite observations and a valid block length and draw count")
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, size=(draws, (n + block_days - 1) // block_days))
    indices = (starts[..., None] + np.arange(block_days)) % n
    samples = values[indices.reshape(draws, -1)[:, :n]]
    absolute = np.abs(samples)
    counts = np.isfinite(absolute).sum(axis=1)
    if (counts == 0).any():
        raise ValueError("A bootstrap sample contains no finite observations")
    means = np.nansum(absolute, axis=1) / counts
    return {
        "n_days": n,
        "n_observations": int(np.isfinite(values).sum()),
        "mae_s": float(np.nanmean(np.abs(values))),
        "ci95_s": [float(x) for x in np.percentile(means, [2.5, 97.5])],
    }


def main() -> None:
    frame = pd.read_parquet(SOURCE).sort_values("gregorian_date")
    dates = pd.to_datetime(frame["gregorian_date"])
    if dates.duplicated().any() or not dates.diff().dropna().eq(pd.Timedelta(days=1)).all():
        raise ValueError("Expected one consecutive row per civil day")
    output = {
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "method": "Circular consecutive-day block bootstrap; first printed ending per matched day",
        "status": "exploratory block-length sensitivity",
        "seed": 20261204,
        "draws": 2000,
        "results": {},
    }
    for element in ("tithi", "nakshatra", "yoga", "sunrise"):
        values = frame[f"{element}_err_sec"].to_numpy(dtype=float)
        output["results"][element] = {
            str(days): block_bootstrap_mae(values, days) for days in (1, 14, 28, 56)
        }
    DESTINATION.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(DESTINATION)


if __name__ == "__main__":
    main()
