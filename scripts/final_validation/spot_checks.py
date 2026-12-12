"""Recompute headline numbers of the other validation scripts from their raw outputs, with separate short code."""
import ast
import math

import numpy as np
import pandas as pd
from common import OUT, experiment, read_json, write_csv

VAKYAS = {1: (0, 12, 3), 2: (0, 24, 9), 3: (1, 6, 22), 4: (1, 18, 44), 5: (2, 1, 19), 6: (2, 14, 9), 7: (2, 27, 13), 8: (3, 10, 33), 9: (3, 24, 9), 10: (4, 7, 58), 11: (4, 21, 58), 118: (3, 19, 54), 119: (4, 3, 26), 120: (4, 17, 12), 121: (5, 1, 11), 122: (5, 15, 19), 123: (5, 29, 34), 124: (6, 13, 52), 237: (8, 5, 46), 238: (8, 19, 46),
          239: (9, 3, 35), 240: (9, 17, 11), 241: (10, 0, 31), 242: (10, 13, 35), 243: (10, 26, 25), 244: (11, 9, 0), 245: (11, 21, 22), 246: (0, 3, 35), 247: (0, 15, 41), 248: (0, 27, 44)}


def main() -> None:
    rows = []

    def check(what, stored, mine, tol):
        rows.append({"quantity": what, "stored": stored, "recomputed": mine, "tolerance": tol, "agrees": bool(abs(stored - mine) <= tol)})
        print(rows[-1])

    with experiment("X-spot-checks", "9.3", "Do short separate calculations give the headline numbers?", limitations=["Checks start from the stored raw files, except for the Vararuci sentences."]):
        # Aryabhata: 57753336 Moon and 488219 apogee revolutions in 1577917500 days, epicycle 31.5 degrees
        r = []
        for day, (s, d, m) in VAKYAS.items():
            moon, apogee = (360 * n / 1577917500 * day for n in (57753336, 488219))
            eq = math.degrees(math.asin(31.5 / 360 * math.sin(math.radians(moon - apogee))))
            r.append(((moon - eq - (30 * s + d + m / 60) + 180) % 360 - 180) * 60)
        check("Vararuci RMS, arcmin", read_json("classical/vararuci/metrics.json")["source_fixed"]["rms_arcmin"], float(np.sqrt(np.mean(np.square(r)))), 0.01)
        ev = pd.read_parquet(OUT / "modern/residuals/all_events.parquet")
        ev = ev[(ev.site == "IMD_Central_Station") & ev.residual_s.notna()]
        e46 = ev[(ev.saka == 1946)]
        days = sorted(e46.date.unique())
        pos = {d: i for i, d in enumerate(days)}
        tab = {k: (np.bincount(g.date.map(pos), g.residual_s, len(days)), np.bincount(g.date.map(pos), minlength=len(days))) for k, g in e46[e46.element.isin(["tithi", "yoga"])].groupby("element")}
        diff = lambda ix: tab["yoga"][0][ix].sum() / tab["yoga"][1][ix].sum() - tab["tithi"][0][ix].sum() / tab["tithi"][1][ix].sum()
        rng = np.random.default_rng(1)
        boot = [diff(((rng.integers(0, len(days), 14)[:, None] + np.arange(28)) % len(days)).ravel()[: len(days)]) for _ in range(4000)]
        ref = pd.read_csv(OUT / "statistics/dependence/block_bootstrap_results.csv").query("saka == 1946 and estimand == 'yoga_minus_tithi'").iloc[0]
        check("Saka 1946 Yoga minus Tithi, s", ref.estimate_s, float(diff(np.arange(len(days)))), 1e-6)
        for q, c in ((0.025, "lo_95_s"), (0.975, "hi_95_s")):
            check(f"its {c}", ref[c], float(np.quantile(boot, q)), 0.2)
        res = pd.read_csv(OUT / "modern/ingresses/residuals.csv")
        col = next(c for c in res if "residual" in c and c.endswith("_s"))
        for m in read_json("modern/ingresses/metrics_by_year.json"):
            check(f"ingress MAE {m['saka']} {m['profile']}, s", m["mae_s"], float(res[(res.saka == m["saka"]) & (res.profile == m["profile"])][col].abs().mean()), 1e-6)
        rob = pd.read_csv(OUT / "attribution/outliers/robust_observation_results.csv").query("data == 'clean' and level == 'day' and allowed == 0").set_index(["case", "days"]).set_size
        sto = pd.read_csv(OUT / "attribution/hidden_program/per_configuration_results.csv").query("role == 'evaluation'").set_index(["case", "days"]).set_size
        check("fresh hidden-program set sizes that differ from a separate counting rule (60 configurations x 4)", 0, int((rob != sto.loc[rob.index]).sum()), 0)
        f = pd.read_csv(OUT / "attribution/hidden_program/per_factor_results.csv").query("role == 'evaluation' and days == 30 and set_reported")
        check("best-fit errors on the factors the set reports, 30 days", 15, int((f.best_fit.astype(str) != f.truth.astype(str)).sum()), 0)
        a = read_json("alignment/summary.json")["independent"]
        write_csv("reproducibility/spot_checks.csv", rows)
        print(a.get("expected_false_alarm_rate_aligned"))


if __name__ == "__main__":
    main()
