"""Map finite-bound near misses for a fixed Swiss Ephemeris experiment."""
from __future__ import annotations

import itertools
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from common import OUT, experiment, write_csv, write_json
from hidden_program import CachedLibrary
from run_blackbox_attribution import FACTORS, REFERENCE, SHAPE, STATIONS, TAU_EVENT_S, TAU_SUN_S, SwissBox, consistency, swe

from beyond_panchanga.attribution.identified_set import attribute
from beyond_panchanga.time.scales import gregorian_to_jd

D, SEED = "attribution/near_miss/", 202612145
GRIDS = {"clock": [1, 2, 5, 10, 15, 20, 30, 40, 60, 120, 180], "ayanamsa": [.25, .5, 1, 2, 5, 10, 20, 30, 60],
         "latitude": [.1, .25, .5, 1, 2, 5, 10, 30], "longitude": [.1, .25, .5, 1, 2, 5, 10, 30],
         "altitude": [.1, .25, .5, 1, 2, 5]}
FACTOR = {"ayanamsa": "ayanamsa", "latitude": "station", "longitude": "station", "altitude": "solar altitude at sunrise"}


class Perturbed(SwissBox):
    def __init__(self, cfg, changes):
        self.changes = changes
        lat, lon = STATIONS[cfg["station"]]
        super().__init__(cfg, (lat + changes.get("latitude", 0) / 60, lon + changes.get("longitude", 0) / 60))

    def lon_sun_moon_aya(self, ut):
        s, m, a = super().lon_sun_moon_aya(ut)
        return s, m, a + self.changes.get("ayanamsa", 0) / 3600

    def sunrise(self, jd0):
        if "altitude" not in self.changes:
            return super().sunrise(jd0)
        threshold = (-47 + self.changes["altitude"]) / 60
        start = jd0 - self.lon / 360
        lo, hi = start + .15, start + .35
        for _ in range(40):
            t = (lo + hi) / 2
            pos = swe.calc_ut(t, swe.SUN, swe.FLG_MOSEPH | swe.FLG_EQUATORIAL)[0]
            ha = np.radians(swe.sidtime(t) * 15 + self.lon - pos[0])
            altitude = np.degrees(np.arcsin(np.sin(np.radians(self.lat)) * np.sin(np.radians(pos[1]))
                                           + np.cos(np.radians(self.lat)) * np.cos(np.radians(pos[1])) * np.cos(ha)))
            lo, hi = (t, hi) if altitude < threshold else (lo, t)
        return (lo + hi) / 2

    def day(self, day):
        jd0 = gregorian_to_jd(day.year, day.month, day.day)
        rise = self.sunrise(jd0)
        crit = rise if self.cfg["critical instant"] == "sunrise" else jd0 - 5.5 / 24
        clock = self.changes.get("clock", 0) / 86400
        minute = lambda t: round((t + clock) * 1440) / 1440
        return {"jd0": jd0, "sunrise": minute(rise), "tithi_index": int(self.angle("tithi", crit) // 12), "month": self.month(crit),
                **{k: minute(self.first_end(k, crit)) for k in ("tithi", "nakshatra", "yoga")}}


def main(long=False):
    """long=True follows all 100 configurations to 30 days and writes beside the first run."""
    D = globals()["D"] + ("long_prefixes/" if long else "")
    schedule = [{k: s * x} for k, magnitudes in GRIDS.items() for x, s in itertools.product(magnitudes, [-1, 1])]
    schedule += [{"clock": 10, "ayanamsa": 10}, {"clock": -10, "ayanamsa": -10}, {"longitude": 2, "altitude": 1}, {}]
    with experiment("A85-near-miss-long" if long else "A85-near-miss", "8.5", "At which perturbation magnitudes does the current identified set reject a near-miss foreign program?",
                    inputs=["data/ephemerides/de440s.bsp", "scripts/run_blackbox_attribution.py"], seed=SEED,
                    frozen={"perturbations": schedule, "all_configurations_prefixes": [1, 3], "configurations": 100,
                            "long_prefix_subset": "all configurations, prefixes 10 and 30" if long else "first 12 configurations, prefixes 10 and 30",
                            "base_altitude": "−47 arcmin for an independently evaluated continuous horizon threshold"},
                    tolerances={"event_s": TAU_EVENT_S, "sunrise_s": TAU_SUN_S},
                    limitations=[("" if long else "Long prefixes cover 12 determinate base configurations. ") + "Clock shifts act before printing; changing only the clock may leave printed observations identical."]):
        rng = np.random.default_rng(SEED)
        space = [c for c in itertools.product(*FACTORS.values()) if c[0] == "-47'" and c[2] == "event"]
        order = rng.choice(len(space), 100, replace=False)
        lib = CachedLibrary()
        conclusions, base_rows = [], []
        for i, chosen in enumerate(order):
            cfg = dict(zip(FACTORS, space[chosen]))
            start = date(2026, 3, 22) + timedelta(days=int(rng.integers(-730, 365)))
            nmax = 30 if long or i < 12 else 3
            days = [start + timedelta(days=int(k)) for k in rng.choice(365, nmax, replace=False)]
            base_rows.append({"base_id": i, "configuration": cfg, "observation_dates": [d.isoformat() for d in days]})
            for p in schedule:
                changed = {FACTOR[k] for k in p if k in FACTOR}
                collision = "altitude" in p and len(p) == 1 and f"{-47 + p['altitude']:g}'" in FACTORS["solar altitude at sunrise"]
                status = "candidate collision" if collision else ("foreign" if p else "unperturbed")
                box = Perturbed(cfg, p)
                ok = np.ones(SHAPE, dtype=bool)
                for n, d in enumerate(days, 1):
                    ok &= consistency(lib, box.day(d))
                    if n not in (1, 3, 10, 30):
                        continue
                    got = attribute(ok, FACTORS, REFERENCE)
                    unaffected = {k: v for k, v in got.identified.items() if k not in changed}
                    conclusions.append({"base_id": i, "perturbation": str(p), "days": n, "status": status,
                                        "rejected": got.n_consistent == 0, "set_size": got.n_consistent,
                                        "abstained": not got.identified, "unaffected_correct": sum(cfg[k] == v for k, v in unaffected.items()),
                                        "unaffected_wrong": sum(cfg[k] != v for k, v in unaffected.items()),
                                        "apparent_perturbed_factor_reported": sum(k in got.identified for k in changed),
                                        "reported": str(got.identified)})
            if (i + 1) % 10 == 0:
                print(f"{i + 1} base configurations", flush=True)
        f = pd.DataFrame(conclusions)
        target = OUT / D / "raw_results.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        f.to_parquet(target, index=False)
        write_csv(D + "base_scenarios.csv", base_rows)
        g = f.groupby(["perturbation", "days", "status"])
        vals = g.agg(cases=("base_id", "size"), rejected=("rejected", "sum"), rate=("rejected", "mean"),
                     abstention=("abstained", "mean"), median_set=("set_size", "median")).reset_index()
        write_csv(D + "rejection_curves.csv", vals.to_dict("records"))
        errs = g[["unaffected_correct", "unaffected_wrong", "apparent_perturbed_factor_reported"]].sum().reset_index()
        write_csv(D + "factor_error_curves.csv", errs.to_dict("records"))
        write_json(D + "perturbation_manifest.json", {"grid": GRIDS, "units": {"clock": "s", "ayanamsa": "arcsec",
                   "latitude": "arcmin", "longitude": "arcmin", "altitude": "arcmin"}, "schedule": schedule})
        write_json(D + "summary.json", {"n_base": len(base_rows), "rows": len(f), "by_prefix": f.groupby("days").rejected.agg(["count", "sum"]).to_dict()})


if __name__ == "__main__":
    main(sys.argv[1:] == ["long"])
