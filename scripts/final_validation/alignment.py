"""Separate shared-engine convention plumbing from independent ephemeris agreement."""
from __future__ import annotations

import json
from itertools import product

import numpy as np

from common import OUT, ROOT, experiment, write_csv, write_json
from faultlib import BOUND, CENTRAL, Almanac, compare, context, frozen_metamorphic, frozen_property
from run_fault_study import structural
from verification import HELD, detection

SOURCE = "data/golden_vectors/imd_1946_heldout.json"
SEED = 20261212


def main():
    original_path = "baseline/frozen_results/results/processed/e3_real_defects.json"
    original = json.loads((OUT / original_path).read_text(encoding="utf-8"))
    offsets = [0.0, 22.4107910 - 23.8570923, 23.7602400 - 23.8570923, -24.2]
    stations = [CENTRAL, (28.65, 77.2167), (13.0667, 80.25), (22.5833, 88.3833), (18.9667, 72.8333)]
    altitudes = [-47, -50, -34, -16, 0]
    with experiment("A71-alignment", "7.1", "What is the false-alarm rate with and without convention alignment under two reference engines?",
                    inputs=[SOURCE], roles={SOURCE: "365 previously examined civil dates"}, seed=SEED, tolerances=BOUND,
                    frozen={"n_variants": 100, "suite_days": 12, "altitudes_arcmin": altitudes, "stations": stations,
                            "extra_ayanamsas_deg": offsets, "design": "historical sampling, with replacement"},
                    statistics="Hypergeometric probability of a flag in 12 civil dates, averaged over 100 variants",
                    limitations=["Both engines share the replay calendar assignment and event-solving code."]):
        data = json.loads((ROOT / SOURCE).read_text(encoding="utf-8"))["daily"][:365]
        days = [d["gregorian_date"] for d in data]
        de, ae, aya = context()
        rng = np.random.default_rng(SEED)
        unaligned = {name: Almanac(engine, aya, HELD) for name, engine in (("internal", de), ("independent", ae))}
        rows = {tier: [] for tier in unaligned}
        reasons = []
        for i in range(100):
            cfg = {"alt": float(rng.choice(altitudes)), "purnimanta": bool(rng.integers(2)),
                   "extra_aya": float(rng.choice(offsets)), "station": stations[int(rng.integers(5))]}
            if cfg == {"alt": -47.0, "purnimanta": False, "extra_aya": 0.0, "station": CENTRAL}:
                cfg["alt"] = -50.0
            sut = Almanac(de, aya, HELD, cfg)
            own = np.any([frozen_property(sut), frozen_metamorphic(sut, lambda e: Almanac(de, aya, HELD, cfg | e)), structural(sut)], axis=0)
            for tier, aligned in (("internal", sut), ("independent", Almanac(ae, aya, HELD, cfg))):
                a = own | compare(sut, aligned, BOUND)
                u = own | compare(sut, unaligned[tier], BOUND)
                rows[tier].append({"variant": i, **cfg, "sut": "skyfield_de440s", "reference":
                                   ("skyfield_de440s" if tier == "internal" else "astronomy_engine_vsop"),
                                   "critical_instant": "sunrise", "days": len(days), "aligned_alerts": int(a.sum()),
                                   "unaligned_alerts": int(u.sum()), "aligned_p12": detection(int(a.sum()), len(days)),
                                   "unaligned_p12": detection(int(u.sum()), len(days))})
                for j in np.flatnonzero(a | u):
                    reasons.append({"tier": tier, "variant": i, "date": days[j], "aligned_alert": bool(a[j]), "unaligned_alert": bool(u[j]),
                                    "classification": "shared rule alert" if own[j] else ("unresolved independent engine discrepancy" if a[j] else "convention mismatch removed by alignment")})
        write_csv("alignment/internal_consistency_results.csv", rows["internal"])
        write_csv("alignment/independent_engine_results.csv", rows["independent"])
        write_csv("alignment/false_alarm_classification.csv", reasons)
        write_csv("alignment/alignment_capability_matrix.csv", [
            {"tier": tier, "setting": key, "aligned": True, "method": mode}
            for tier, (key, mode) in product(rows, (("sunrise altitude", "shared angular input"), ("station", "common latitude and longitude"),
                ("ayanamsa", "shared time-dependent spline and offset"), ("month rule", "shared lunation assignment")))])
        write_json("alignment/original_experiment_manifest.json", {"evidence": original_path, "source": "scripts/run_fault_study.py",
                   "sut": "DE440s", "reference": "Astronomy Engine", "shared": "calendar assignment and convention plumbing",
                   "metrics": original["legitimate_variants"]})
        write_json("alignment/summary.json", {k: {"expected_false_alarm_rate_aligned": np.mean([r["aligned_p12"] for r in rs]),
                                                 "expected_false_alarm_rate_not_aligned": np.mean([r["unaligned_p12"] for r in rs]),
                                                 "flagged_day_share_aligned": sum(r["aligned_alerts"] for r in rs) / (len(rs) * len(days))}
                                              for k, rs in rows.items()})


if __name__ == "__main__":
    main()
