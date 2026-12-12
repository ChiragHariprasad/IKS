"""Retrospective within-edition longitude and lunar-speed inference."""
import math

import numpy as np
import pandas as pd

from common import OUT, ROOT, experiment, write_csv, write_json
from inference import DRAWS, LENGTHS, SEED
from residuals import PROFILE, S46, civil_jd, load

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import wrap_180

NIRLON = "modern/nirlon/daily_angular_residuals.csv"
D = "statistics/dependence/"


def main():
    with experiment("S52-longitude-blocks", "4.6,5.2", "How sensitive are longitude biases and lunar-speed slopes to civil-day dependence and printed outliers?",
                    inputs=[S46, f"reports/final_validation/{NIRLON}", "data/ephemerides/de440s.bsp", f"data/profiles/{PROFILE}.yaml"],
                    roles={S46: "retrospective printed 1 arcsec", NIRLON: "independent wider-precision bulletin, retrospective"},
                    seed=SEED, frozen={"block_lengths": LENGTHS, "draws": DRAWS, "outlier_sensitivity": "legacy 5 arcsec threshold, Saka 1946 only",
                                        "acfs_through_days": 56, "regression": "lunar sidereal residual on instantaneous lunar speed"},
                    statistics="Circular civil-day bootstrap with annual and source strata. Angular residual sign is model minus reference."):
        eng = get_engine("skyfield_de440s", ROOT)
        profile = ProfileRegistry(ROOT / "data/profiles").get(PROFILE)
        ref = load(S46)
        rows = []
        for r in ref["daily"][:365]:
            d = r["gregorian_date"]
            t = civil_jd(d)
            st = eng.compute_state(profile, t, scale="TT")
            nxt = eng.compute_state(profile, t + .01, scale="TT")
            obs = ref["longitudes_0h_tt"][d]
            rows.append({"gregorian_date": d, "saka_year": 1946,
                         "sun_residual_arcsec": float(wrap_180(st.sun_sidereal_lon_deg - obs["sun_nirayana_deg"])) * 3600,
                         "moon_residual_arcsec": float(wrap_180(st.moon_sidereal_lon_deg - obs["moon_nirayana_deg"])) * 3600,
                         "lunar_speed_arcsec_s": float(wrap_180(nxt.moon_sidereal_lon_deg - st.moon_sidereal_lon_deg)) / .01 / 24,
                         "elongation_deg": st.elongation_deg})
        write_csv("modern/nirlon/saka1946_longitude_checks.csv", rows)
        precise = pd.read_csv(OUT / NIRLON)
        f = pd.concat([pd.DataFrame(rows), precise], ignore_index=True)
        estimates, acf = [], []
        for year, df in f.groupby("saka_year"):
            a = df.sort_values("gregorian_date")[["sun_residual_arcsec", "moon_residual_arcsec", "lunar_speed_arcsec_s"]].to_numpy()
            for sample in (["all", "legacy_5arcsec_filter"] if year == 1946 else ["all"]):
                good = (np.max(np.abs(a[:, :2]), axis=1) <= 5) if sample == "legacy_5arcsec_filter" else np.ones(len(a), bool)
                filtered = np.where(good[:, None], a, np.nan)
                for column, name in ((0, "sun"), (1, "moon")):
                    u = filtered[:, column]
                    ac = []
                    for lag in range(1, min(56, len(u) - 2) + 1):
                        x, y = u[:-lag], u[lag:]
                        ok = np.isfinite(x) & np.isfinite(y)
                        r = np.corrcoef(x[ok], y[ok])[0, 1]
                        ac.append(r)
                        acf.append({"saka": year, "sample": sample, "body": name, "lag_days": lag, "acf": r, "paired": int(ok.sum())})
                    first_nonpositive = next((k for k, r in enumerate(ac) if r <= 0), len(ac))
                    effective = good.sum() / (1 + 2 * sum(ac[:first_nonpositive]))
                    estimates.append({"saka": year, "sample": sample, "estimand": name + "_effective_n", "estimate": effective, "available_days": int(good.sum())})
                def moments(data):
                    s, l, v = (data[..., i] for i in range(3))
                    vm, lm, sm = np.nanmean(v, axis=-1), np.nanmean(l, axis=-1), np.nanmean(s, axis=-1)
                    slope = (np.nanmean(v * l, axis=-1) - vm * lm) / (np.nanmean(v * v, axis=-1) - vm * vm)
                    return np.stack([sm, lm, lm - sm, slope], axis=-1)
                point = moments(filtered)
                for length in LENGTHS:
                    rng = np.random.default_rng(SEED)
                    starts = rng.integers(0, len(a), (DRAWS, math.ceil(len(a) / length)))
                    indices = ((starts[..., None] + np.arange(length)) % len(a)).reshape(DRAWS, -1)[:, :len(a)]
                    vals = moments(filtered[indices])
                    ci = np.nanquantile(vals, [.05 / 16, .025, .975, 1 - .05 / 16], axis=0)
                    for i, k in enumerate(("sun_arcsec", "moon_arcsec", "moon_minus_sun_arcsec", "lunar_speed_slope_s")):
                        estimates.append({"saka": year, "sample": sample, "estimand": k, "estimate": point[i],
                                          "available_days": int(good.sum()), "block_days": length,
                                          "lo95": ci[1, i], "hi95": ci[2, i], "lo_bonferroni_8": ci[0, i], "hi_bonferroni_8": ci[3, i]})
        write_csv(D + "longitude_block_bootstrap.csv", estimates)
        write_csv(D + "longitude_autocorrelation.csv", acf)


if __name__ == "__main__":
    main()
