"""Tasks 8.1, 8.2, 8.3, 8.7, 8.8: what the first attribution runs left open.

* the original 300 configurations again, now with one row per configuration and factor
* the spline library against the production engine, and the distance of every true prediction from its bound
* prefix behaviour and the label rule on real observations
* an identified set that allows m wrong observations (or days), with its price in accepted foreign programs
"""
from __future__ import annotations

import itertools
import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from attribution_audit import OLD, interval
from common import OUT, experiment, read_json, write_csv, write_json
from hidden_program import HORIZONS, CachedLibrary
from run_blackbox_attribution import ELEMENTS, FACTORS, REFERENCE, SEED, SHAPE, STATIONS, TAU_EVENT_S, TAU_SUN_S, SwissBox, consistency

from beyond_panchanga.attribution.identified_set import attribute
from beyond_panchanga.events.solver import find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry

H, R = "attribution/hidden_program/", "attribution/outliers/"
KINDS = ["Fagan-Bradley true", "Surya-siddhanta true", "Yukteshwar true", "station 0.5-2 deg off", "clock 3-10 min off"]


def legacy(rng):
    """The draws of run_blackbox_attribution.main, in the same order: 300 inside cases, then 100 outside ones."""
    for i in range(300):
        cfg = {f: str(rng.choice(v)) for f, v in FACTORS.items() if f != "solar position instant"} | {"solar position instant": "event"}
        start = date(2000, 1, 5) + timedelta(days=int(rng.integers(0, 10600)))
        days = [start + timedelta(days=int(x)) for x in np.sort(rng.choice(365, 30, replace=False))]
        box = SwissBox(cfg)
        yield "inside", i, cfg, [box.day(days[j]) for j in rng.permutation(30)]
    for c in range(100):
        kind, station, clock = KINDS[c % len(KINDS)], None, 0.0
        cfg = {f: str(rng.choice(v)) for f, v in FACTORS.items()} | {"solar position instant": "event"}
        if kind.startswith("station"):
            la, lo = STATIONS[cfg["station"]]
            station = (la + float(rng.uniform(0.5, 2)) * rng.choice([-1, 1]), lo + float(rng.uniform(0.5, 2)) * rng.choice([-1, 1]))
        elif kind.startswith("clock"):
            clock = float(rng.uniform(3, 10)) * rng.choice([-1, 1]) / 1440
        else:
            cfg["ayanamsa"] = kind
        start = date(2000, 1, 5) + timedelta(days=int(rng.integers(0, 10600)))
        box, obs = SwissBox(cfg, station), []
        for x in rng.permutation(365)[:30]:
            o = box.day(start + timedelta(days=int(x)))
            obs.append(o | {k: o[k] + clock for k in ELEMENTS})
        yield kind, c, cfg, obs


def violations(lib, o) -> np.ndarray:
    """How many of one day's printed values (at most six) each configuration misses."""
    alts, sts, insts, scales, ayas, _, months = FACTORS.values()
    bad, jd0 = np.zeros(SHAPE, np.int16), o["jd0"]
    far = lambda kind, ay, sc: np.min(np.abs(lib.ends(kind, ay, sc, jd0 - 1.3, jd0 + 2.6) - o[kind])) * 86400 > TAU_EVENT_S
    for i, sc in enumerate(scales):
        bad[:, :, :, i] += far("tithi", ayas[0], sc)
        for (j, ay), kind in itertools.product(enumerate(ayas), ("nakshatra", "yoga")):
            bad[:, :, :, i, j] += far(kind, ay, sc)
    for (a, alt), (s, st), p in itertools.product(enumerate(alts), enumerate(sts), range(len(insts))):
        rise = lib.sunrise(float(alt[:-1]), st, p * 5.5 / 24, jd0)
        bad[a, s, p] += abs(rise - o["sunrise"]) * 86400 > TAU_SUN_S
        for (c, crit), (i, sc) in itertools.product(enumerate((rise, jd0 - 5.5 / 24)), enumerate(scales)):
            el = float(lib.angle("tithi", ayas[0], sc, np.array(crit)))
            bad[a, s, p, i, :, c] += min(el % 12, 12 - el % 12) > 0.05 and int((el % 360) // 12) != o["tithi_index"]
    for j, ay in enumerate(ayas):
        m, guard = lib.month(ay, "TT", jd0 + 0.02)
        e = float(lib.angle("tithi", ay, "TT", np.array(jd0 + 0.02))) % 360
        if guard >= 0.35 and abs(e - 180) >= 8:
            for q, name in enumerate(months):
                bad[:, :, :, :, j, :, q] += (m + (name == "purnimanta" and e >= 180)) % 12 != o["month"]
    return bad


def outcome(got, cfg, retained: bool) -> str:
    if not got.n_consistent:
        return "no admissible candidate"
    if any(cfg[f] != v for f, v in got.identified.items()):
        return "incorrect factor"
    if not retained:
        return "truth excluded"
    return "complete identification" if got.status == "identified" else "ambiguous"


def direct_check(lib) -> dict:
    from beyond_panchanga.astronomy import get_engine
    from skyfield.framelib import ecliptic_frame
    from common import ROOT
    eng, prof = get_engine("skyfield_de440s", ROOT), ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1")
    rng = np.random.default_rng(SEED)
    tt = np.sort(rng.uniform(lib.lo + 1, lib.hi - 1, 4000))
    e = eng.earth.at(eng.ts.tt_jd(tt))
    arc = lambda body, spline: float(np.abs((spline(tt) - e.observe(body).apparent().frame_latlon(ecliptic_frame)[1].degrees + 180) % 360 - 180).max() * 3600)
    t = eng.ts.ut1_jd(tt)
    out = {"n_instants": len(tt), "max_sun_arcsec": arc(eng.sun, lib.sun), "max_moon_arcsec": arc(eng.moon, lib.moon), "max_delta_t_s": float(np.abs(lib.dt(tt) - (t.tt - tt)).max() * 86400)}
    gaps = []
    for lo in rng.uniform(lib.lo + 2, lib.hi - 32, 20):
        roots = np.array([r.jd_ut for r in find_tithi_boundaries(eng, prof, lo, lo + 30)])
        lib_roots = lib.ends("tithi", "Lahiri true", "TT", lo - 1, lo + 31)
        gaps += [float(np.min(np.abs(lib_roots - r)) * 86400) for r in roots]
    return out | {"n_tithi_endings": len(gaps), "max_tithi_ending_gap_s": max(gaps), "mean_tithi_ending_gap_s": float(np.mean(gaps)), "note": "Production endings use UTC-based input; the library uses UT1, so up to 0.9 s of UT1-UTC enters."}


def main() -> None:
    old = read_json(OLD)
    with experiment("A83-legacy-per-configuration", "8.1,8.2,8.3,8.8", "Does every original configuration reproduce, and how are errors, sizes and bound margins distributed over configurations?",
                    inputs=["scripts/run_blackbox_attribution.py", f"reports/final_validation/{OLD}", "data/ephemerides/de440s.bsp"], seed=SEED, frozen={"cases": 300, "outside": 100, "prefix_days": HORIZONS, "bounds_s": [TAU_EVENT_S, TAU_SUN_S]},
                    statistics="Exact binomial intervals over configurations; cluster bootstrap with 4000 draws of whole configurations"):
        lib, rows, trace, data, prefix = CachedLibrary(), [], [], [], []
        ix = {k: list(FACTORS).index(k) for k in FACTORS}
        for kind, i, cfg, obs in legacy(np.random.default_rng(SEED)):
            bad = [violations(lib, o) for o in obs]
            for o, b in zip(obs[:2], bad):
                assert np.array_equal(b == 0, consistency(lib, o)), "the counting rule must equal the frozen rule"
            data.append((kind, i, cfg, bad))
            inside = kind == "inside"
            truth = tuple(FACTORS[f].index(cfg[f]) for f in FACTORS) if inside else None
            ok, before, lost, grew = np.ones(SHAPE, bool), {}, 0, 0
            for n, (o, b) in enumerate(zip(obs, bad), 1):
                new = ok & (b == 0)
                got = attribute(new, FACTORS, REFERENCE)
                grew += int(new.sum() > ok.sum())
                lost += got.n_consistent > 0 and any(got.identified.get(k) != v for k, v in before.items())
                ok, before = new, got.identified
                if inside:
                    near = lambda k: float(np.min(np.abs(lib.ends(k, cfg["ayanamsa"], cfg["time scale"], o["jd0"] - 1.3, o["jd0"] + 2.6) - o[k])) * 86400)
                    rise = lib.sunrise(float(cfg["solar altitude at sunrise"][:-1]), cfg["station"], 0.0, o["jd0"])
                    crit = rise if cfg["critical instant"] == "sunrise" else o["jd0"] - 5.5 / 24
                    el = float(lib.angle("tithi", "tropical", cfg["time scale"], np.array(crit)))
                    trace.append({"case": i, "observation": n, "ayanamsa": cfg["ayanamsa"], **{f"{k}_abs_residual_s": near(k) for k in ("tithi", "nakshatra", "yoga")}, "sunrise_abs_residual_s": abs(rise - o["sunrise"]) * 86400,
                                  "label_distance_deg": min(el % 12, 12 - el % 12), "label_equal": int((el % 360) // 12) == o["tithi_index"], "label_used": min(el % 12, 12 - el % 12) > 0.05})
                if n in HORIZONS:
                    rows.append({"cohort": kind, "case": i, "days": n, "configuration": cfg, "status": got.status, "set_size": got.n_consistent, "reported": len(got.identified), "identified": got.identified,
                                 "wrong": sum(cfg[f] != v for f, v in got.identified.items()) if inside else None, "retained_truth": bool(ok[truth]) if inside else None, "outcome": outcome(got, cfg, bool(ok[truth])) if inside else ("rejected" if not got.n_consistent else "accepted")})
            prefix.append({"cohort": kind, "case": i, "prefixes_where_the_set_grew": grew, "prefixes_where_a_reported_factor_was_withdrawn": lost})
        write_csv(H + "legacy_per_configuration.csv", rows)
        write_csv(H + "legacy_true_candidate_margins.csv", trace)
        write_csv("attribution/prefix_monotonicity.csv", prefix)
        f, t = pd.DataFrame(rows), pd.DataFrame(trace)
        new = [(r["status"], r["set_size"]) for r in rows if r["cohort"] == "inside"]
        stored = [(c[f"n{n}"]["status"], c[f"n{n}"]["consistent"]) for c in old["cases"] for n in HORIZONS]
        fresh = pd.read_csv(OUT / H / "per_configuration_results.csv")
        fresh = fresh[fresh.role == "evaluation"].assign(cohort="fresh 300")
        rng, table = np.random.default_rng(SEED), []
        for cohort, g in (("original 300", f[f.cohort == "inside"]), ("fresh 300", fresh)):
            for n, d in g.groupby("days"):
                N, wrong = len(d), d.wrong.astype(int)
                full = int((d.status == "identified").sum())
                draw = d.reported.to_numpy()[rng.integers(0, N, (4000, N))].sum(1) / (7 * N)
                table.append({"cohort": cohort, "days": n, "configurations": N, "factor_coverage": d.reported.sum() / (7 * N), "factor_coverage_cluster_ci95": [float(q) for q in np.quantile(draw, [0.025, 0.975])], "factors_reported": int(d.reported.sum()), "wrong_factors": int(wrong.sum()),
                              "configurations_with_an_error": int((wrong > 0).sum()), "error_upper_95_one_sided": float(1 - 0.05 ** (1 / N)) if not (wrong > 0).any() else interval(int((wrong > 0).sum()), N, 0.1)[1], "fully_identified": full, "fully_identified_ci95": interval(full, N),
                              "truth_excluded": int((~d.retained_truth.astype(bool)).sum()), "empty": int((d.set_size == 0).sum()), "median_set_size": float(d.set_size.median())})
        write_csv(H + "table_xiv_compatible.csv", table)
        margins = {c: {"n": len(t), "max_s": float(t[c].max()), "p99_s": float(t[c].quantile(0.99)), "bound_s": TAU_SUN_S if "sunrise" in c else TAU_EVENT_S} for c in t if c.endswith("residual_s")}
        outside = f[f.cohort != "inside"]
        summary = {"same_status_and_size_as_stored": sum(a == b for a, b in zip(new, stored)), "compared": len(stored), "outside_rejected": {int(n): int((g.set_size == 0).sum()) for n, g in outside.groupby("days")}, "stored_outside": old["outside_space"], "true_configuration_margins": margins,
                   "margin_by_ayanamsa_max_s": t.groupby("ayanamsa")[["nakshatra_abs_residual_s", "yoga_abs_residual_s"]].max().to_dict(), "labels": {"used": int(t.label_used.sum()), "used_and_equal": int((t.label_used & t.label_equal).sum()), "skipped_near_boundary": int((~t.label_used).sum()), "skipped_and_unequal": int((~t.label_used & ~t.label_equal).sum())},
                   "prefix": {k: int(pd.DataFrame(prefix)[k].sum()) for k in ("prefixes_where_the_set_grew", "prefixes_where_a_reported_factor_was_withdrawn")}, "outcomes_original_300": {int(n): g.outcome.value_counts().to_dict() for n, g in f[f.cohort == "inside"].groupby("days")}, "library_against_production": direct_check(lib)}
        write_json(H + "legacy_replay_summary.json", summary)
        print(json.dumps({k: v for k, v in summary.items() if k != "stored_outside"}, indent=1, default=str))
    with experiment("A87-robust-observations", "8.7", "What does allowing m wrong observations or days gain on corrupted programs, and what does it cost in accepted foreign ones?",
                    inputs=[f"reports/final_validation/{H}raw_observations.parquet", f"reports/final_validation/{H}per_configuration_results.csv"], seed=202612144, frozen={"m": [0, 1, 2, 3], "levels": ["observation", "day"], "prefixes": HORIZONS, "inside_sample": 60, "foreign": "the 100 outside cases of the original benchmark"},
                    limitations=["Optional variant. Strict attribution is unchanged and reported separately.", "Corruptions are synthetic."]):
        inside = pd.read_parquet(OUT / H / "raw_observations.parquet")
        inside = inside[inside.role == "evaluation"]
        cfgs = pd.read_csv(OUT / H / "per_configuration_results.csv").drop_duplicates("case").set_index("case").configuration
        rng, robust = np.random.default_rng(202612144), []

        def record(name, case, cfg, counts, n):
            truth = tuple(FACTORS[f].index(cfg[f]) for f in FACTORS) if cfg else None
            for level, total in (("observation", np.sum(counts[:n], 0)), ("day", np.sum([c > 0 for c in counts[:n]], 0))):
                for m in range(4):
                    got = attribute(total <= m, FACTORS, REFERENCE)
                    robust.append({"data": name, "case": case, "days": n, "level": level, "allowed": m, "set_size": got.n_consistent, "status": got.status, "reported": len(got.identified), "retained_truth": bool(total[truth] <= m) if cfg else None,
                                   "wrong": sum(cfg[f] != v for f, v in got.identified.items()) if cfg else None, "configuration_has_error": any(cfg[f] != v for f, v in got.identified.items()) if cfg else None})

        for case in rng.choice(inside["case"].unique(), 60, replace=False):
            g = inside[inside["case"] == case].sort_values("ordinal")
            clean, cfg = g[["jd0", "sunrise", "tithi", "nakshatra", "yoga", "tithi_index", "month"]].to_dict("records"), json.loads(cfgs[case])
            counts, sign = [violations(lib, o) for o in clean], int(rng.choice([-1, 1]))
            late = lambda o, s: o | {"yoga": o["yoga"] + sign * s / 86400}
            changes = {"clean": {}, **{f"one ending {s} s": {0: late(clean[0], s)} for s in (30, 60, 120, 300)}, "three endings 120 s": {j: late(clean[j], 120) for j in (0, 2, 4)}, "one label": {0: clean[0] | {"tithi_index": (clean[0]["tithi_index"] + 5) % 30}},
                       "three values of one day": {0: late(clean[0], 120) | {"month": (clean[0]["month"] + 2) % 12, "tithi": clean[0]["tithi"] + sign * 120 / 86400}}}
            for name, edit in changes.items():
                c = [violations(lib, edit[j]) if j in edit else x for j, x in enumerate(counts)]
                for n in HORIZONS:
                    record(name, int(case), cfg, c, n)
        for kind, i, _, bad in data:
            if kind != "inside":
                for n in HORIZONS:
                    record("foreign: " + kind, i, None, bad, n)
        write_csv(R + "robust_observation_results.csv", robust)
        r = pd.DataFrame(robust)
        foreign = r.data.str.startswith("foreign")
        trade = []
        for (n, level, m), g in r.groupby(["days", "level", "allowed"]):
            f_, c_ = g[foreign[g.index]], g[~foreign[g.index]]
            acc = int((f_.set_size > 0).sum())
            trade.append({"days": n, "level": level, "allowed": m, "foreign": len(f_), "foreign_accepted": acc, "foreign_accepted_ci95": interval(acc, len(f_)), "foreign_complete_but_false_identification": int((f_.status == "identified").sum()),
                          **{f"retained_{k}": float(x.retained_truth.astype(bool).mean()) for k, x in c_.groupby("data")}, "inside_mean_reported": float(c_[c_.data == "clean"].reported.mean()), "inside_configurations_with_error": int(c_.configuration_has_error.astype(bool).sum())})
        write_csv(R + "foreign_acceptance_tradeoff.csv", trade)
        print(pd.DataFrame(trade)[["days", "level", "allowed", "foreign_accepted", "foreign_complete_but_false_identification", "retained_one ending 120 s", "retained_three endings 120 s", "inside_mean_reported", "inside_configurations_with_error"]].to_string())


if __name__ == "__main__":
    main()
