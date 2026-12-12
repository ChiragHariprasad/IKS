"""Add published station clocks, lunar labels and longitude values to the event ledger."""
from __future__ import annotations

import shutil

import numpy as np
import pandas as pd

from common import OUT, ROOT, experiment, write_csv
from reproduce_city_tables import EVENTS, parabola_times, textbook_sun
from residuals import S46, S47, civil_jd, load

from beyond_panchanga.time.scales import jd_to_ist_iso, utc_to_tt_jd

D = "modern/residuals/"
CENTRAL = D + "central_station_events.parquet"
EVENTS_OUT = D + "all_events.parquet"
MONTHS = "modern/months/per_day_assignments.csv"
NIRLON = "modern/nirlon/daily_angular_residuals.csv"
SD46 = "modern/nirlon/saka1946_longitude_checks.csv"


def main():
    if not (OUT / CENTRAL).exists():
        shutil.copy2(OUT / EVENTS_OUT, OUT / CENTRAL)
    sources = [S46, S47, *[f"reports/final_validation/{x}" for x in (CENTRAL, MONTHS, NIRLON, SD46)]]
    with experiment("M41-unified-residuals", "4.1", "What event observations and related state comparisons are available across the source editions?",
                    inputs=sources, roles={S46: "retrospective previously examined daily labels", S47: "published bulletin timings and longitudes"},
                    frozen={"city_algorithm": "textbook Sun and quadratic interpolation using printed station coordinates",
                            "label_comparison": "DE440 amanta at printed sunrise", "timing_scope": "available printed events only"},
                    limitations=["The 1947 materials supply bulletin station times and longitude observations. No daily Saka 1947 angular event endings were available in this input set."]) as m:
        central = pd.read_parquet(OUT / CENTRAL).assign(site="IMD_Central_Station", reference_source="daily almanac or solar ingress table")
        rows = []
        for city, data in load(S47)["smrs_stations"].items():
            obs = data["rows"]
            days = [r["gregorian_date"] for r in obs]
            j0 = np.array([civil_jd(d) - 5.5 / 24 for d in days])
            for sign, key, centers in EVENTS:
                label = key.split("_")[0]
                pred = parabola_times(textbook_sun, j0, data["printed_latitude_deg"], data["printed_longitude_deg"], sign, centers)
                for i, d in enumerate(days):
                    printed = obs[i].get(key)
                    if printed is None:
                        continue
                    t = j0[i] + pred[i] / 24 if np.isfinite(pred[i]) else None
                    year = 1947 if d < "2026-03-22" else 1948
                    dt = (pred[i] - printed) * 3600 if t is not None else None
                    rows.append({"saka": year, "date": d, "reference_id": f"smrs/{city}/{d}/{label}", "site": city, "element": label,
                                 "status": "matched" if t is not None else "unmatched", "reference_source": "city SMRS bulletin",
                                 "dataset_role": "retrospective published bulletin", "printed_jd_utc": j0[i] + printed / 24,
                                 "computed_jd_utc": t, "computed_jd_tt": utc_to_tt_jd(t) if t is not None else None,
                                 "computed_ist": jd_to_ist_iso(t) if t is not None else None, "residual_s": dt,
                                 "abs_residual_s": abs(dt) if dt is not None else None, "precision_s": 60, "rounding_half_width_s": 30,
                                 "outside_rounding": abs(dt) > 30 if dt is not None else None,
                                 "time_scale_provenance": "Textbook reconstruction from UTC coordinate; the TT field represents the converted estimated clock instant."})
        months = pd.read_csv(OUT / MONTHS)
        for r in months[months.engine == "skyfield_de440s"].itertuples():
            rows.append({"saka": r.saka, "date": r.date, "reference_id": f"month/{r.saka}/{r.date}", "site": "IMD_Central_Station",
                         "element": "lunar_month", "status": "matched" if r.match_amanta else "disagreement",
                         "printed_label": r.reference_month, "computed_label": r.amanta, "month_status": r.month_status,
                         "computed_tithi_step": r.tithi_step, "reference_source": "daily almanac label",
                         "dataset_role": "retrospective published label"})
        for file, source, precision in ((NIRLON, "Nirlon bulletin", .0001), (SD46, "Saka 1946 printed longitude table", 1)):
            data = pd.read_csv(OUT / file)
            for r in data.itertuples():
                for body in ("sun", "moon"):
                    rows.append({"saka": r.saka_year, "date": r.gregorian_date, "site": "geocentric",
                                 "reference_id": f"longitude/{r.saka_year}/{r.gregorian_date}/{body}",
                                 "element": body + "_longitude", "status": "matched", "reference_source": source,
                                 "dataset_role": "retrospective published longitude", "computed_jd_tt": civil_jd(r.gregorian_date),
                                 "angular_residual_arcsec": getattr(r, body + "_residual_arcsec"), "angular_precision_arcsec": precision,
                                 "local_angular_speed_arcsec_s": r.lunar_speed_arcsec_s if body == "moon" else None})
        full = pd.concat([central, pd.DataFrame(rows)], ignore_index=True)
        assert not full["reference_id"].duplicated().any()
        full.to_parquet(OUT / EVENTS_OUT, index=False)
        counted = full.groupby(["saka", "site", "element", "status"]).size().rename("count").reset_index()
        write_csv(D + "unified_observation_inventory.csv", counted.to_dict("records"))
        m["outputs"] = [CENTRAL, EVENTS_OUT, D + "unified_observation_inventory.csv"]


if __name__ == "__main__":
    main()
