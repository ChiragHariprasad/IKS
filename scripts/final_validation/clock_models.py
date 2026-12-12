"""Cross-edition checks of additive and angular-speed-dependent clock models."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from common import OUT, experiment, write_csv, write_json
from inference import fit, window_nll

D = "modern/clock_offset/"
S = "modern/residuals/all_events.parquet"
KINDS = ["tithi", "karana", "nakshatra", "yoga"]


def main():
    with experiment("M42-clock-models", "4.2,5.3", "Do parameters estimated on Saka 1948 predict clock residuals in Saka 1946?",
                    inputs=[f"reports/final_validation/{S}"], roles={"1948": "calibration", "1946": "retrospective evaluation"},
                    frozen={"events": KINDS,
                            "mean_structures": ["one shared", "by element", "one shared with separate scatter", "mean plus angular speed"],
                            "rounding": "nearest minute; fixed floor and ceiling checked separately"},
                    statistics="Normal interval likelihood. Fit development only. Evaluate frozen parameters by log likelihood on the earlier edition.",
                    limitations=["An additive rounding threshold and an additive physical clock bias are mathematically confounded by minute-rounded timestamps."]):
        frame = pd.read_parquet(OUT / S)
        frame = frame[frame.element.isin(KINDS) & frame.residual_s.notna()]
        dev, eval_ = (frame[frame.saka == year].copy() for year in (1948, 1946))
        tau = 30.0
        all_fit = fit(dev.residual_s.to_numpy())
        separate = {k: fit(s.residual_s.to_numpy()) for k, s in dev.groupby("element")}
        offset = np.array([separate[k]["jitter_s"] for k in KINDS]).clip(.01)
        def loss(p, d, form):
            if form == "separate scatter":
                return sum(window_nll(d.loc[d.element == k, "residual_s"].to_numpy(), p[0], np.exp(p[i + 1]), tau) for i, k in enumerate(KINDS))
            speed = d.local_angular_speed_arcsec_s.to_numpy() - float(dev.local_angular_speed_arcsec_s.mean())
            return window_nll(d.residual_s.to_numpy() - p[1] * speed, p[0], np.exp(p[2]), tau)
        tests, params = [], {}
        for name, p0, bounds in (("separate scatter", [all_fit["bias_s"], *np.log(offset)], [(None, None)] + [(-7, 5)] * 4),
                                 ("angular speed", [all_fit["bias_s"], 0, np.log(max(.01, all_fit["jitter_s"]))], [(None, None), (-1000, 1000), (-7, 5)])):
            res = minimize(loss, p0, args=(dev, name), method="L-BFGS-B", bounds=bounds)
            params[name] = {"theta": res.x.tolist(), "optimizer_success": bool(res.success), "message": str(res.message),
                            "evaluation_nll": loss(res.x, eval_, name), "development_nll": float(res.fun)}
            tests.append({"hypothesis": name, "development_nll": res.fun, "evaluation_nll": loss(res.x, eval_, name), "converged": bool(res.success)})
        tests.extend([
            {"hypothesis": "shared", "development_nll": all_fit["nll"],
             "evaluation_nll": window_nll(eval_.residual_s.to_numpy(), all_fit["bias_s"], all_fit["jitter_s"])},
            {"hypothesis": "separate", "development_nll": sum(a["nll"] for a in separate.values()),
             "evaluation_nll": sum(window_nll(s.residual_s.to_numpy(), separate[k]["bias_s"], separate[k]["jitter_s"]) for k, s in eval_.groupby("element"))},
        ])
        for name, shift in (("round to nearest", 0), ("floor", -30), ("ceiling", 30)):
            tests.append({"hypothesis": name + " with no physical clock bias",
                          "development_nll": window_nll(dev.residual_s.to_numpy(), -shift, all_fit["jitter_s"]),
                          "evaluation_nll": window_nll(eval_.residual_s.to_numpy(), -shift, all_fit["jitter_s"])})
        write_csv(D + "hypothesis_results.csv", tests)
        write_json(D + "development_parameters.json", params | {"shared": all_fit, "separate_by_element": separate})
        write_json(D + "unresolved_components.json", {
            "conversion": "UTC, TT, UT1 and IST are retained in the residual table. TAI follows TT − 32.184 seconds. No production clock correction was applied.",
            "offset_identifiability": "A displaced rounding window has the same likelihood as an opposite constant clock term.",
            "remaining": ["IMD intermediate clock precision", "original production interpolation", "unmeasured implementation time chain"],
        })


if __name__ == "__main__":
    main()
