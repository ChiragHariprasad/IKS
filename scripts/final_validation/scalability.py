"""Measure cold and warm legacy prediction costs and candidate-set reduction."""
import time

import numpy as np
import pandas as pd
import psutil

from common import OUT, experiment, write_csv, write_json
from hidden_program import CachedLibrary
from run_blackbox_attribution import FACTORS, REFERENCE, SHAPE, consistency

from beyond_panchanga.attribution.identified_set import attribute

D = "attribution/scalability/"
SOURCE = "attribution/hidden_program/raw_observations.parquet"


def cache_counts(lib):
    return {name: getattr(lib, name).cache_info()._asdict() for name in ("ends", "sunrise", "month")}


def main():
    with experiment("A89-scalability", "8.9", "What are the costs of prediction and finite-set reduction at the current grid size?",
                    inputs=[f"reports/final_validation/{SOURCE}", "data/ephemerides/de440s.bsp", "scripts/run_blackbox_attribution.py"],
                    frozen={"candidate_axis_solar_altitude_sizes": [1, 2, 3, 5], "observed_configurations": 8,
                            "prefixes": [1, 3, 10, 30], "aggregation_repetitions": 100},
                    limitations=["Reduced grids benchmark intersection and reporting over restricted masks. Original prediction always evaluates the full grid.",
                                 "RSS snapshots approximate peak observed resident memory at observation boundaries."]):
        process = psutil.Process()
        raw = pd.read_parquet(OUT / SOURCE)
        raw = raw[raw.role == "evaluation"]
        ids = sorted(raw["case"].unique())[:8]
        timings, reductions, sizes = [], [], []
        t0 = time.perf_counter()
        start_rss = process.memory_info().rss
        lib = CachedLibrary()
        write_json(D + "library_build.json", {"elapsed_s": time.perf_counter() - t0,
                   "resident_memory_bytes_at_start": start_rss, "resident_memory_bytes_after": process.memory_info().rss})
        columns = ["jd0", "sunrise", "tithi", "nakshatra", "yoga", "tithi_index", "month"]
        for key in ids:
            r = raw[raw["case"] == key].sort_values("ordinal")
            values = r[columns].to_dict("records")
            base_masks = []
            for stage in ("cold", "warm"):
                before = cache_counts(lib)
                t0 = time.perf_counter()
                peak, state = process.memory_info().rss, np.ones(SHAPE, bool)
                for n, obs in enumerate(values, 1):
                    mask = consistency(lib, obs)
                    if stage == "cold":
                        base_masks.append(mask)
                    else:
                        assert np.array_equal(mask, base_masks[n - 1])
                    state &= mask
                    rss = process.memory_info().rss
                    peak = max(peak, rss)
                    reductions.append({"case": int(key), "cache_state": stage, "observations": n, "remaining": int(state.sum()), "rss_bytes": rss})
                    if n in (1, 3, 10, 30):
                        after = cache_counts(lib)
                        hit = sum(after[k]["hits"] - before[k]["hits"] for k in after)
                        miss = sum(after[k]["misses"] - before[k]["misses"] for k in after)
                        timings.append({"case": int(key), "cache_state": stage, "observations": n, "candidates": int(np.prod(SHAPE)),
                                        "cacheable_predictions": hit + miss, "evaluated_cache_misses": miss, "cache_hits": hit,
                                        "cache_hit_rate": hit / (hit + miss), "seconds": time.perf_counter() - t0,
                                        "peak_observed_rss_bytes": peak})
            for n, a in ((n, a) for n in (1, 3, 10, 30) for a in (1, 2, 3, 5)):
                masks = np.stack(base_masks[:n])[:, :a]
                factors = FACTORS | {"solar altitude at sunrise": FACTORS["solar altitude at sunrise"][:a]}
                before = time.perf_counter()
                for _ in range(100):
                    result = attribute(masks.all(axis=0), factors, REFERENCE)
                sizes.append({"case": int(key), "observations": n, "candidates": int(masks[0].size), "remaining": result.n_consistent,
                              "set_reduction_and_summary_s": (time.perf_counter() - before) / 100})
        write_csv(D + "end_to_end.csv", timings)
        write_csv(D + "candidate_reduction.csv", reductions)
        write_csv(D + "set_scale.csv", sizes)
        write_json(D + "factor_dependencies.json", {"event_roots": ["ayanamsa (excluding tithi)", "time scale", "date"],
                   "sunrise": ["station", "solar altitude", "solar evaluation instant", "date"],
                   "critical_instant_label": ["critical instant", "sunrise-dependent station and solar settings", "time scale", "date"],
                   "month_label": ["date", "ayanamsa", "naming rule", "candidate-specific guard"],
                   "scope": "Dependencies inspected in the tested consistency routine. No replacement factorization was introduced."})


if __name__ == "__main__":
    main()
