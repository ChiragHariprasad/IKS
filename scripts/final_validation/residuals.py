"""Reconstruct observation-level IMD residuals with an auditable event match."""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from common import OUT, ROOT, experiment, write_csv
from evaluate_saka1946_heldout import MATCH_DAYS, eot_dec, horizon_table

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.events.solver import _find_angular_crossings, find_nakshatra_boundaries, find_tithi_boundaries, find_yoga_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd, jd_to_datetime_utc, jd_to_ist_iso, load_benchmark_locations

GOLD = "data/golden_vectors/"
S46 = GOLD + "imd_1946_heldout.json"
S47 = GOLD + "imd_1947_1948_out_of_sample.json"
S48 = GOLD + "imd_1948se_daily.json"
PROFILE = "imd_pac_variable_ayanamsa_de440_v1"
ELEMENTS = ("tithi", "karana", "nakshatra", "yoga")


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def civil_jd(d):
    return gregorian_to_jd(*map(int, d.split("-")))


def endings(day, kind, year):
    if year == 1946:
        return day[f"{kind}_end_ist_hours"]
    return [int(h) + int(m) / 60 for h, m in re.findall(r"\bh\.\s*(\d{1,2})[-:](\d{2})\b", day[f"{kind}_raw"])]


def main():
    ingress = "modern/ingresses/residuals.csv"
    with experiment("M41-residuals", "4.1", "What are the complete matched and unmatched timestamps in the two available daily editions?",
                    inputs=[S46, S47, S48, f"reports/final_validation/{ingress}", f"data/profiles/{PROFILE}.yaml", "data/ephemerides/de440s.bsp"],
                    roles={S46: "previously examined temporal holdout", S47: "longitude reference only", S48: "development"},
                    frozen={"element_boundaries_deg": [12, 6, 360 / 27, 360 / 27], "matching": "monotone unique root within time gate; earliest copy wins",
                            "sunrise_sunset_model": "event + 5.5 h", "longitude_timestamps": "00:00 TT"},
                    tolerances={"event_gate_s": MATCH_DAYS * 86400, "minute_precision_s": 60, "other_clock_precision_s": 1},
                    limitations=["Primary timing comparisons use only IMD-compatible DE440s.", "Printed labels and month transition traces are in separate artifacts."]) as m:
        eng = get_engine("skyfield_de440s", ROOT)
        profile = ProfileRegistry(ROOT / "data/profiles").get(PROFILE)
        station = load_benchmark_locations(ROOT)["IMD_Central_Station"]
        rows = []

        def add(year, day, kind, ordinal, observed, t, index=None, status="matched", precision=60, data=None):
            rows.append({"saka": year, "date": day, "reference_id": f"{year}/{day}/{kind}/{ordinal}", "element": kind, "ordinal": ordinal,
                         "event_index": index, "status": status, "printed_jd_utc": observed, "computed_jd_utc": t,
                         "computed_ist": jd_to_ist_iso(t) if t is not None else None, "precision_s": precision,
                         "rounding_half_width_s": precision / 2 if precision else None,
                         "residual_s": (t - observed) * 86400 if t is not None and observed is not None else None,
                         "dataset_role": "development" if year == 1948 else ("retrospective holdout" if year == 1946 else "published reference"),
                         **(data or {})})

        for year, days in ((1946, load(S46)["daily"][:365]), (1948, load(S48))):
            jds = np.array([civil_jd(d["gregorian_date"]) - 5.5 / 24 for d in days])
            lo, hi = jds[0] - 1, jds[-1] + 3
            roots = {"tithi": find_tithi_boundaries(eng, profile, lo, hi),
                     "karana": _find_angular_crossings(lambda t: eng.compute_state(profile, t).elongation_deg,
                                                        lo, hi, 6.0, 0.25, "tithi_boundary", profile, eng.engine_id, station.location_id, sector_count=60),
                     "nakshatra": find_nakshatra_boundaries(eng, profile, lo, hi),
                     "yoga": find_yoga_boundaries(eng, profile, lo, hi)}
            used = {k: set() for k in roots}
            times = {k: np.asarray([e.jd_ut for e in es]) for k, es in roots.items()}
            horizon = {name: horizon_table(eng, jds, station.latitude_deg, station.longitude_deg, sign, "event + 5.5 h")
                       for name, sign in (("sunrise", -1), ("sunset", 1))}
            noon = horizon_table(eng, jds, station.latitude_deg, station.longitude_deg, 0, "event")
            eqtime = eot_dec(eng, jds + noon / 86400)[0] * 86400
            for i, (j, day) in enumerate(zip(jds, days)):
                d = day["gregorian_date"]
                for kind, t in horizon.items():
                    add(year, d, kind, 1, j + day[f"{kind}_ist_hours"] / 24, j + t[i] / 86400)
                for kind in ELEMENTS:
                    for ordinal, hours in enumerate(endings(day, kind, year), 1):
                        obs = j + hours / 24
                        ix = np.flatnonzero(np.abs(times[kind] - obs) <= MATCH_DAYS)
                        if len(ix) != 1:
                            add(year, d, kind, ordinal, obs, None, status="unmatched" if not len(ix) else "ambiguous")
                        elif int(ix[0]) in used[kind]:
                            add(year, d, kind, ordinal, obs, None, status="duplicate_root")
                        else:
                            ident = int(ix[0])
                            used[kind].add(ident)
                            event = roots[kind][ident]
                            add(year, d, kind, ordinal, obs, event.jd_ut, round((event.target_deg % 360) / ({"tithi": 12, "karana": 6}.get(kind, 360 / 27))))
                if (observed := day.get("local_noon_central_station_ist_s")) is not None:
                    add(year, d, "local_noon", 1, j + observed / 86400, j + noon[i] / 86400, precision=1)
                if (observed := day.get("equation_of_time_s")) is not None:
                    add(year, d, "equation_of_time", 1, None, None, precision=1,
                        data={"printed_value_s": observed, "computed_value_s": eqtime[i], "residual_s": eqtime[i] - observed})
        for r in pd.read_csv(OUT / ingress).itertuples():
            if r.profile == PROFILE:
                add(r.saka, r.gregorian_date, "solar_ingress", 1, r.printed_jd_utc,
                    r.computed_jd_utc if r.matched else None, int(r.target_sidereal_lon_deg / 30),
                    status="matched" if r.matched else "unmatched")
        frame = pd.DataFrame(rows)
        frame["abs_residual_s"] = frame["residual_s"].abs()
        frame["outside_rounding"] = frame["abs_residual_s"] > frame["rounding_half_width_s"]
        timed = frame["computed_jd_utc"].notna()
        ts = eng.ts.from_datetimes([jd_to_datetime_utc(t) for t in frame.loc[timed, "computed_jd_utc"]])
        frame.loc[timed, "computed_jd_tt"] = ts.tt
        frame.loc[timed, "computed_jd_ut1"] = ts.ut1
        frame.loc[timed, "delta_t_s"] = ts.delta_t
        frame.loc[timed, "dut1_s"] = ts.dut1
        frame.loc[timed, "time_scale_provenance"] = "Skyfield pinned dependency timescale; UTC input, IST UTC+05:30"
        for lunar, body in ((False, eng.sun), (True, eng.moon)):
            from skyfield.framelib import ecliptic_frame
            def longitude(dt):
                astro = eng.earth.at(eng.ts.tt_jd(ts.tt + dt)).observe(body)
                return astro.apparent().frame_latlon(ecliptic_frame)[1].degrees
            v = ((longitude(0.01) - longitude(-0.01) + 180) % 360 - 180) / (0.02 * 24)
            frame.loc[timed, "lunar_speed_arcsec_s" if lunar else "solar_speed_arcsec_s"] = v
        s, l = frame["solar_speed_arcsec_s"], frame["lunar_speed_arcsec_s"]
        for kind, speed in (("tithi", l - s), ("karana", l - s), ("nakshatra", l), ("yoga", l + s), ("solar_ingress", s)):
            frame.loc[frame["element"] == kind, "local_angular_speed_arcsec_s"] = speed
        d = "modern/residuals/"
        path = OUT / d / "all_events.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, index=False)
        audit = frame.groupby(["saka", "element", "status"], dropna=False).size().rename("count").reset_index()
        write_csv(d + "event_matching_audit.csv", audit.to_dict("records"))
        for name, keys in (("daily_summary", ["saka", "date", "element"]), ("residual_summary_by_element", ["saka", "element"])):
            stats = frame.groupby(keys).agg(printed=("status", "size"), residuals=("residual_s", "count"),
                                            mean_s=("residual_s", "mean"), mae_s=("abs_residual_s", "mean"),
                                            max_abs_s=("abs_residual_s", "max"), outside_rounding=("outside_rounding", "sum")).reset_index()
            write_csv(d + name + ".csv", stats.to_dict("records"))
        m["outputs"] = [d + x for x in ("all_events.parquet", "event_matching_audit.csv", "daily_summary.csv", "residual_summary_by_element.csv")]


if __name__ == "__main__":
    main()
