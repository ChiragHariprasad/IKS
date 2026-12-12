"""Render figures from the delivered experiment summary tables."""
import ast

import matplotlib.pyplot as plt
import pandas as pd

from common import OUT
from label_flip import panels


def save(fig, relative):
    path = OUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    panels(pd.read_csv(OUT / "uncertainty/label_flip/calibration_bins.csv"))
    f = pd.read_csv(OUT / "attribution/baselines/risk_coverage_curves.csv")
    p = pd.read_csv(OUT / "attribution/baselines/matched_coverage_results.csv")
    fig, axes = plt.subplots(2, 2, figsize=(8, 6), layout="constrained", sharex=True, sharey=True)
    for ax, n in zip(axes.flat, (1, 3, 10, 30)):
        s = f[(f["days"] == n) & (f["cohort"] == "evaluation")].sort_values("coverage")
        ax.plot(s["coverage"], s["conditional_error"], ".-", label="Best-fit threshold curve")
        for r in p[p["days"] == n].itertuples():
            ax.scatter(r.factor_coverage, r.conditional_error, label=r.method)
        ax.set(title=f"{n} observation days", xlabel="Factor coverage", ylabel="Conditional error rate")
    axes[0, 0].legend(fontsize=7)
    save(fig, "attribution/baselines/plots/risk_coverage.png")
    f = pd.read_csv(OUT / "modern/interpolation/heldout_results.csv")
    fig, ax = plt.subplots(figsize=(6, 4), layout="constrained")
    exact = f[f["order"] == 0].iloc[0]
    ax.axhline(exact.nll_per_event, color="0.4", linestyle="--", label="Exact roots")
    for n, d in f[f["order"] != 0].groupby("order"):
        ax.plot(d.hours, d.nll_per_event, marker="o", label=f"Order {n}")
    ax.set(xlabel="Interpolation grid spacing (hours)", ylabel="Evaluation NLL per event", xscale="log")
    ax.legend()
    save(fig, "modern/interpolation/plots/evaluation_likelihood.png")
    near = OUT / "attribution/near_miss/rejection_curves.csv"
    if near.exists():
        f = pd.read_csv(near)
        data = []
        for r in f[f.status == "foreign"].itertuples():
            perturb = ast.literal_eval(r.perturbation)
            if len(perturb) == 1:
                (factor, magnitude), = perturb.items()
                data.append({"factor": factor, "deviation": magnitude, "days": r.days, "rejection_rate": r.rate})
        fig, axes = plt.subplots(2, 3, figsize=(11, 6), layout="constrained", sharey=True)
        for ax, (factor, panel) in zip(axes.flat, pd.DataFrame(data).groupby("factor")):
            for days, group in panel.groupby("days"):
                group = group.sort_values("deviation")
                ax.plot(group.deviation, group.rejection_rate, marker=".", label=f"{days} days")
            units = "seconds" if factor == "clock" else ("arcseconds" if factor == "ayanamsa" else "arcminutes")
            ax.set(title=factor.title(), xlabel=f"Signed deviation ({units})", ylabel="Rejection rate")
        axes.flat[0].legend(fontsize=7)
        axes.flat[-1].set_visible(False)
        save(fig, "attribution/near_miss/plots/rejection.png")


if __name__ == "__main__":
    main()
