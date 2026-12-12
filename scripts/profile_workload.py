"""Where the time goes for one identical workload per engine: 30 civil days at the central station, cold caches."""
from __future__ import annotations

import json
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from beyond_panchanga.astronomy.factory import get_engine
from beyond_panchanga.calendar import evaluate_civil_day
from beyond_panchanga.events import find_conjunctions, find_solar_ingresses
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.provenance import sha256_json
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations

ROOT = Path(__file__).resolve().parents[1]
DAYS, REPEATS = 30, 5


def main() -> None:
    reg, loc = ProfileRegistry(ROOT / "data/profiles"), load_benchmark_locations(ROOT)["IMD_Central_Station"]
    out = {"days": DAYS, "repeats": REPEATS, "engines": {}}
    for engine_id, profile_id in (("siddhanta_exact", "saura_paksa_burgess_v1"), ("astronomy_engine_vsop", "imd_pac_variable_ayanamsa_de440_v1"), ("skyfield_de440s", "imd_pac_variable_ayanamsa_de440_v1")):
        profile, runs = reg.get(profile_id), []
        t = time.perf_counter()
        get_engine(engine_id, ROOT)
        load_s = time.perf_counter() - t
        for _ in range(REPEATS):
            engine = type(get_engine(engine_id, ROOT))
            engine = engine(ROOT) if engine_id == "skyfield_de440s" else engine()
            spent = {"position": 0.0, "altitude": 0.0}
            calls = {"position": 0, "altitude": 0}

            def timed(fn, key):
                def call(*a, **k):
                    s = time.perf_counter()
                    try:
                        return fn(*a, **k)
                    finally:
                        spent[key] += time.perf_counter() - s
                        calls[key] += 1
                return call
            engine.compute_state, engine.solar_altitude_deg = timed(engine.compute_state, "position"), timed(engine.solar_altitude_deg, "altitude")
            jd = gregorian_to_jd(2026, 3, 22)
            conj, ingr = find_conjunctions(engine, profile, jd - 35, jd + 70), find_solar_ingresses(engine, profile, jd - 35, jd + 70)
            spent.update(position=0.0, altitude=0.0)
            calls.update(position=0, altitude=0)
            t = time.perf_counter()
            recs = [evaluate_civil_day(engine, profile, date(2026, 3, 22) + timedelta(days=i), loc, conj, ingr) for i in range(DAYS)]
            total = time.perf_counter() - t
            t = time.perf_counter()
            sha256_json([r.model_dump(mode="json") for r in recs])
            hashing = time.perf_counter() - t
            runs.append({"ms_per_day": total / DAYS * 1e3, "positions_per_day": calls["position"] / DAYS, "altitudes_per_day": calls["altitude"] / DAYS,
                         "share_positions": spent["position"] / total, "share_altitude": spent["altitude"] / total, "hashing_ms_per_day": hashing / DAYS * 1e3})
        out["engines"][engine_id] = {"load_s": load_s, **{k: float(np.median([r[k] for r in runs])) for k in runs[0]}}
    (ROOT / "results/processed/e7_workload_profile.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
