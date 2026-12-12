"""Macros, tables and figures for the revised manuscript, generated only from stored result files."""
from __future__ import annotations

import json
import sys
from math import sqrt
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
GEN, PROC, FIG = ROOT / "manuscript/generated", ROOT / "results/processed", ROOT / "results/figures"
INK, MUTED, BLUE, ORANGE, AQUA = "#191919", "#666666", "#2a78d6", "#eb6834", "#1baf7a"
AYA, TITHI, NAK, YOGA, KAR = "ayan\\={a}\\d{m}\\'{s}a", "\\textit{Tithi}", "\\textit{Nak\\d{s}atra}", "\\textit{Yoga}", "\\textit{Kara\\d{n}a}"


def load(name: str) -> dict:
    return json.loads((PROC / f"{name}.json").read_text(encoding="utf-8"))


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}\\%"


def big(n: int) -> str:
    return f"{n:,}".replace(",", "{,}")


def rng(v: dict, d: int = 2, key: str = "ci95") -> str:
    return f"[{v[key][0]:.{d}f}, {v[key][1]:.{d}f}]"


def ci(v: dict, d: int = 2, key: str = "ci95") -> str:
    return f"${rng(v, d, key)}$"


def table(name: str, caption: str, label: str, cols: str, head: str, rows: list[str], wide: bool = False, note: str = "") -> None:
    env, width = ("table*", "\\textwidth") if wide else ("table", "\\columnwidth")
    note = f"\\\\[2pt]\\raggedright\\scriptsize {note}\n" if note else ""
    (GEN / name).write_text(
        f"\\begin{{{env}}}[t]\n\\centering\n\\caption{{{caption}}}\n\\label{{{label}}}\n\\scriptsize\n\\resizebox{{{width}}}{{!}}{{\n"
        f"\\begin{{tabular}}{{{cols}}}\n\\toprule\n{head} \\\\\n\\midrule\n" + " \\\\\n".join(rows)
        + f" \\\\\n\\bottomrule\n\\end{{tabular}}\n}}\n{note}\\end{{{env}}}\n", encoding="utf-8")


def classical(m: dict[str, str]) -> None:
    cls = load("e1_classical_validation")
    ss = cls["imd_surya_siddhanta_2024"]
    names = {"sun": "Mean Sun", "moon": "Mean Moon", "sun_apogee": "Solar apogee", "moon_apogee": "Lunar apogee", "moon_node": "Lunar node"}
    ids = ("saura_paksa_burgess_v1", "ardharatrike_paksa_v1", "arya_paksa_commentary_v1")
    fmt = lambda v: f"${v:+.2f}''$" if abs(v) < 60 else f"${v / 60:+.1f}'$" if abs(v) < 3600 else f"${v / 3600:+.2f}^\\circ$"
    table("rev_classical.tex", "Classical Engine Minus IMD's Own \\textit{S\\={u}rya-siddh\\={a}nta} Computation (\\textit{Rashtriya Panchang} 1946~SE, Printed p.~186; 21 March 2024, 05:30~IST).",
          "tab:classical", "lrrr", "Element & \\textit{Saura} & \\textit{\\={A}rdhar\\={a}trika} & \\textit{\\={A}rya}",
          [f"{names[k]} & " + " & ".join(fmt(ss[p][k]) for p in ids) for k in names],
          note="IMD's table follows the \\textit{S\\={u}rya-siddh\\={a}nta}, so only the \\textit{Saura} column tests agreement. The other columns show that the test separates the traditions; they do not validate those profiles.")
    s, dr = ss[ids[0]], cls["dershowitz_reingold_true_longitudes"]
    other = dr["moon_apogee_revs_488199"]
    lab, it, root = cls["saka1948_month_labels"], cls["intercalation_1900_2050"], cls["root_accuracy"]
    m |= {
        "RevSsSun": f"{abs(s['sun']):.2f}", "RevSsMoon": f"{abs(s['moon']):.1f}", "RevSsMoonSec": f"{abs(s['moon']) / 0.549:.0f}",
        "RevSsRestMax": f"{max(abs(s[k]) for k in ('sun_apogee', 'moon_apogee', 'moon_node')):.2f}",
        "RevDrN": big(dr["n"]), "RevDrOtherMax": f"{other['moon_max_arcsec'] / 60:.1f}", "RevDrOtherTithi": pct(1 - other["tithi_agreement"]),
        "RevFloatGain": f"{cls['float64_vs_rational_mean_moon_max_arcsec'] * 1e5:.0f}\\times10^{{-5}}",
        "RevAdhikaDays": str(lab["printed_adhika_days"]), "RevMonthOkFortyEight": str(lab["n"] - len(lab["mismatch"])),
        "RevRepeatFortyEight": str(lab["repeated_tithi_days"]), "RevSkipFortyEight": str(lab["skipped_tithi_days"]),
        "RevLunations": big(it["lunations"]), "RevAdhikaN": str(it["adhika"]), "RevKshayaN": str(it["kshaya"]),
        "RevRootMax": f"{root['max_abs_ms']:.2f}", "RevRootN": str(root["n"])}


def modern(m: dict[str, str]) -> None:
    held, mech, hor = load("e1_saka1946_heldout"), load("e1_residual_mechanisms"), load("e2_horizons_frames")
    ev, hev = mech["events"], held["events"]
    rows = []
    for key, name in (("tithi", TITHI), ("nakshatra", NAK), ("yoga", YOGA)):
        for y in ("1948", "1946"):
            e = ev[y][key]
            rows.append(f"{name}, {y}{' (held out)' if y == '1946' else ''} & {e['matched']}/{e['printed']} & {e['mae_s']:.2f} & {ci(e['mae'])} & ${e['mean_s']:+.2f}$ & {ci(e['mean'])} & {e['max_abs_s']:.1f} & {e['n_over_30s']}")
    k = hev["karana"]
    rows.append(f"{KAR}, 1946 (held out) & {k['matched']}/{k['printed_endings']} & {k['mae_s']:.2f} & {ci(k['mae'])} & ${k['mean_s']:+.2f}$ & {ci(k['mean'])} & {k['max_abs_s']:.1f} & {k['n_over_30s']}")
    table("rev_events.tex", "Event Endings Against IMD's Printed Minutes, Counting Every Printed Ending Once. Saka 1948 Is Development Data; Saka 1946 Was Evaluated With the Frozen Profile.",
          "tab:events", "lrrlrlrr", "Element, year & Matched & MAE (s) & 95\\% CI & Mean (s) & 95\\% CI & Max (s) & $>30$\\,s", rows, wide=True,
          note="Residual is model minus printed time. Intervals come from a circular block bootstrap over civil days (28-day blocks, 4{,}000 draws). Nearest-minute printing alone gives an expected MAE of 15.00\\,s.")
    yt, lab, lon, ay, sr = held["yoga_minus_tithi_mean_s"], held["labels"], held["longitudes"], held["ayanamsa_minus_printed_arcsec"], held["sunrise_sunset"]
    n, good_t, good_m = lab["n"], lab["n"] - len(lab["tithi_mismatch"]), lab["n"] - len(lab["month_mismatch"])
    two = [hev["tithi"], hev["nakshatra"]]
    miss = {q: sr[q]["fewest_minutes_missed_by_one_offset"] for q in sr}
    table("rev_hypotheses.tex", "Hypotheses Written Down Before the Saka~1946 Tables Were Compared With the Model, and Their Outcomes.", "tab:hypotheses",
          "lp{5.6cm}p{7.6cm}l", "ID & Hypothesis (from Saka 1947--48 data) & Held-out result & Outcome", [
              f"C1 & {TITHI} and {NAK} endings lie at the rounding floor & {sum(v['matched'] for v in two)}/{sum(v['printed_endings'] for v in two)} matched; MAE {two[0]['mae_s']:.2f} and {two[1]['mae_s']:.2f}\\,s & confirmed",
              f"C2 & {YOGA} offset is more negative than the {TITHI} offset & ${yt['estimate']:+.2f}$\\,s, 95\\% {ci(yt)}; simultaneous {ci(yt, key='ci99.375')} & not robust",
              f"C3 & The 2026 anchor reproduces the 13 printed {AYA} values of 2024--25 & largest difference ${ay['max_abs']:.2f}''$ & confirmed",
              f"C4 & Sun minus Moon longitude bias is $+0.239''$ & ${lon['sun_minus_moon_arcsec']:+.3f}''$, 95\\% {ci(lon['sun_minus_moon'], 3)} & confirmed",
              f"C5 & Lunar residual is proportional to lunar speed & ${lon['moon_speed_slope_s']:+.2f}$\\,s, 95\\% {ci(lon['moon_speed_slope'])} & inconclusive",
              f"C6 & The Sun's place is taken 5.5\\,h after sunrise and sunset & {miss['event + 5.5 h']}/{2 * n} minutes missed, against {miss['event']} (event) and {miss['local noon']} (noon) & confirmed",
              f"C7 & {KAR} endings lie at the rounding floor & {k['matched']}/{k['printed_endings']} matched; MAE {k['mae_s']:.2f}\\,s & confirmed",
              f"C8 & Sunrise {TITHI} and \\textit{{Am\\={{a}}nta}} month labels are reproduced & {good_t}/{n} and {good_m}/{n} & confirmed"], wide=True,
          note="Eight hypotheses were tested, so the simultaneous interval for C2 uses level $1-0.05/8$. C5 needs finer longitudes than the $1''$ values printed for 1946.")
    total = sum(v["printed_endings"] for v in hev.values())
    m |= {"RevHeldEndings": big(total), "RevHeldMatched": big(sum(v["matched"] for v in hev.values())), "RevHeldTithiMae": f"{hev['tithi']['mae_s']:.1f}",
          "RevHeldYogaMae": f"{hev['yoga']['mae_s']:.1f}", "RevRepeat": str(lab["repeated_tithi_days"]), "RevSkip": str(lab["skipped_tithi_days"]), "RevHeldDays": str(n),
          "RevYtEst": f"{yt['estimate']:+.2f}", "RevYtCi": rng(yt), "RevYtCiSim": rng(yt, key="ci99.375")}

    a, n5, n6 = mech["anchor"], mech["nirlon"]["imd_eq5"], mech["nirlon"]["iau2006_2000a"]
    block = lambda d, b: [
        f"Sun bias & ${d['sun_mean_arcsec']:+.4f}''$ & {ci(d['sun_mean'], 4)}", f"Moon bias & ${d['moon_mean_arcsec']:+.4f}''$ & {ci(d['moon_mean'], 4)}",
        f"Moon minus Sun & ${d['moon_minus_sun_arcsec']:+.4f}''$ & {ci(d['moon_minus_sun'], 4)}", f"Slope of Moon residual on lunar speed & ${d['moon_speed_slope_s']:+.3f}$\\,s & {ci(d['moon_speed_slope'], 3)}",
        f"Moon SD before / after the slope & ${d['moon_sd_arcsec']:.4f}'' / {d['moon_sd_after_slope_arcsec']:.4f}''$ & ---",
        f"Anchor correction allowed by {b['n_consistent']} printed values & \\multicolumn{{2}}{{l}}{{$[{b['lower_arcsec']:+.3f}'', {b['upper_arcsec']:+.3f}'']$}}"]
    first, second = block(n5, a["imd_eq5"]), block(n6, a["iau2006_2000a"])
    first[0] = "\\multicolumn{3}{l}{\\textit{IMD-compatible profile (Lieske 1977 precession, 14-term IAU 1980 nutation)}} \\\\\n" + first[0]
    second[0] = "\\midrule\n\\multicolumn{3}{l}{\\textit{Physically consistent profile (IAU 2006/2000A throughout)}} \\\\\n" + second[0]
    table("rev_nirlon.tex", f"Residuals (Model Minus IMD) Against the $0.0001''$ Nirayana Longitudes, and the Anchor Correction That the Printed {AYA} Values Allow.", "tab:nirlon",
          "lrl", "Quantity & Estimate & 95\\% block-bootstrap CI", first + second, note=f"{mech['nirlon']['n']} daily values at 00:00 TT, 29 December 2025 to 11 January 2027.")
    lah = load("e1_lahiri_definition")
    m |= {"RevLahTrue": f"{lah['lahiri_with_nutation_minus_anchor_arcsec']:+.3f}", "RevLahMean": f"{lah['lahiri_without_nutation_minus_anchor_arcsec']:+.1f}"}
    c = mech["clock_offset"]
    m |= {"RevAnchorLo": f"{a['imd_eq5']['lower_arcsec']:+.2f}", "RevAnchorHi": f"{a['imd_eq5']['upper_arcsec']:+.2f}", "RevAnchorN": str(a["imd_eq5"]["n_consistent"]),
          "RevAnchorSixLo": f"{a['iau2006_2000a']['lower_arcsec']:+.2f}", "RevAnchorSixHi": f"{a['iau2006_2000a']['upper_arcsec']:+.2f}",
          "RevSunBias": f"{n5['sun_mean_arcsec']:+.3f}", "RevSunBiasSix": f"{n6['sun_mean_arcsec']:+.3f}", "RevMoonMean": f"{n5['moon_mean_arcsec']:+.3f}",
          "RevMoonSun": f"{n5['moon_minus_sun_arcsec']:+.3f}", "RevMoonLead": f"{-n5['moon_minus_sun_arcsec']:.2f}", "RevMoonSunCi": rng(n5["moon_minus_sun"], 3), "RevSlope": f"{n6['moon_speed_slope_s']:+.2f}",
          "RevSlopeCi": rng(n6["moon_speed_slope"]), "RevNirlonN": str(mech["nirlon"]["n"]), "RevSunLag": f"{n5['sun_lag1_autocorrelation']:.2f}",
          "RevClock": f"{c['both_years']['shared']['bias_s']:+.1f}", "RevClockCi": rng(c["both_years"]["shared"], 1), "RevClockP": f"{c['both_years']['p']:.2f}",
          "RevClockPFortySix": f"{c['1946']['p']:.2f}", "RevClockPFortyEight": f"{c['1948']['p']:.2f}"}

    y46, y48 = mech["sunrise_instant"]["1946"], mech["sunrise_instant"]["1948"]
    q = "fewest_minutes_missed_by_one_offset"
    inst = [("event", "Sunrise or sunset itself"), ("local noon", "Local noon"), ("0h UT", "0h UT"), ("12h UT", "12h UT"), ("event - 5.5 h", "Event $-5.5$\\,h"), ("event + 5.5 h", "Event $+5.5$\\,h (IST read as UT)")]
    table("rev_sunrise.tex", "Instant at Which the Sun's Declination and the Equation of Time Are Taken: Printed Sunrise and Sunset Minutes That No Single Clock Offset Reproduces.", "tab:sunrise",
          "lrrrr", "Instant & \\multicolumn{2}{c}{1948 (730 minutes)} & \\multicolumn{2}{c}{1946, held out (730)} \\\\\n & Missed & NLL & Missed & NLL",
          [f"{t} & {y48[i][q]} & {y48[i]['joint_nll']:.1f} & {y46[i][q]} & {abs(y46[i]['joint_nll']):.1f}" for i, t in inst],
          note="Central station. NLL is the interval-censored negative log-likelihood with free bias and jitter, summed over sunrise and sunset.")
    lo, hi = y46["event + 5.5 h"]["single_offset_interval_s"]
    eq, ct = held["equation_of_time_1s"], mech["city_tables"].values()
    H = lambda b, f, s="mae": hor[b][f][s]
    m |= {"RevSrLo": f"{lo:.2f}", "RevSrHi": f"{hi:.2f}", "RevSrMissFortyEight": str(y48["event + 5.5 h"][q]), "RevSrEventMiss": str(y46["event"][q]), "RevSrNoonMiss": str(y46["local noon"][q]),
          "RevEotNoonSd": f"{eq['local noon']['sd_s']:.2f}", "RevEotOtherSd": f"{eq['12h UT']['sd_s']:.1f}",
          "RevCityJitLo": f"{min(v['jitter_fitted_s'] for v in ct):.1f}", "RevCityJitHi": f"{max(v['jitter_fitted_s'] for v in ct):.1f}", "RevCityBetter": str(sum(v["heldout_nll_fitted"] < v["heldout_nll_printed"] for v in ct)),
          "RevHorSunVec": f"{H('sun', 'icrf_vector_separation_mas', 'max_abs') * 1e5:.0f}\\times10^{{-5}}", "RevHorMoonVec": f"{H('moon', 'icrf_vector_separation_mas', 'max_abs'):.1f}",
          "RevHorSunDate": f"{H('sun', 'iau2006_2000a_minus_horizons_arcsec') * 1e3:.0f}", "RevHorMoonDate": f"{H('moon', 'iau2006_2000a_minus_horizons_arcsec') * 1e3:.0f}"}


def verification(m: dict[str, str]) -> None:
    bugs, ast = load("e3_real_defects"), load("ast_mutation_report")
    lay = ["golden", "property", "metamorphic", "differential", "structural"]
    short = {
        "vara_offset": "Weekday 7 instead of 0", "month_modulo": "Month 12 printed as 0", "sunrise_from_0h_ut": "Sunrise searched from 0h UT", "skipped_limb_missed": "Skipped element not reported",
        "karana_local_clock": f"{KAR} at local clock time used as UT", "skip_judged_24h_later": "Skip judged 24\\,h after sunrise", "purnimanta_by_full_moon": "\\textit{P\\={u}r\\d{n}im\\={a}nta} month from full-moon \\textit{r\\={a}\\'{s}i}",
        "zero_elongation_index": "Index 0 at exactly zero elongation", "truncated_kali_day": "Day count truncated before the Kali epoch", "no_solar_aberration": "Solar aberration omitted",
        "ayanamsa_base_low": f"{AYA} base $132''$ low", "leap_second_frozen": "2026 leap seconds at all epochs", "root_rtol_scaled": "Root tolerance scaled by Julian Date"}
    org = {"webresh/drik-panchanga": "W", "bdsatish/drik-panchanga": "B", "surendrajat/panchang": "S", "this repository": "own"}
    rows = []
    for fid, d in bugs["real_defects"].items():
        p, o = d["detection_probability"], org[d["origin"]]
        where = "this repository" if o == "own" else f"{o} \\texttt{{{d['commit']}}}"
        rows.append(f"{short[fid]} & {where} & " + " & ".join("---" if p[q] == 0 else "1.00" if p[q] > 0.995 else f"{p[q]:.2f}" for q in lay))
    table("rev_defects.tex", "Published Defects Replayed in the Pipeline: Probability That a Suite of 12 Random Days Exposes Each One, by Verification Layer.", "tab:defects",
          "llrrrrr", "Defect & Fixed in & Golden & Property & Metamorphic & Differential & Structural", rows, wide=True,
          note="W: webresh/drik-panchanga; B: bdsatish/drik-panchanga; S: surendrajat/panchang. A dash means that no day of Saka~1946 exposes the defect. The property and metamorphic checks were fixed before the corpus was collected. The structural rules were written afterwards, so their column is a development result.")
    sub, leg, sz = bugs["layer_subsets"], bugs["legitimate_variants"], bugs["smallest_detected_error"]
    full, frozen = sub["+".join(lay)], sub["golden+property+metamorphic+differential"]
    m |= {"RevBugN": str(bugs["n_real_defects"]), "RevBugFrozen": str(frozen["always_or_mostly_detected"]), "RevBugFull": str(full["always_or_mostly_detected"]), "RevBugFullExp": f"{full['expected_detected']:.1f}",
          "RevBugFrozenExp": f"{frozen['expected_detected']:.1f}", "RevBugNever": str(full["never_detected"]), "RevBugDiff": f"{sub['differential']['expected_detected']:.1f}", "RevBugGold": f"{sub['golden']['expected_detected']:.1f}",
          "RevBugMeta": f"{sub['metamorphic']['expected_detected']:.1f}", "RevBugStruct": f"{sub['structural']['expected_detected']:.1f}", "RevBugProp": f"{sub['property']['expected_detected']:.0f}",
          "RevBugGoldStruct": f"{sub['golden+structural']['expected_detected']:.1f}", "RevBugDiffStruct": f"{sub['differential+structural']['expected_detected']:.1f}",
          "RevFpAligned": pct(leg["expected_false_alarm_rate_aligned"]), "RevFpRaw": pct(leg["expected_false_alarm_rate_not_aligned"], 0), "RevFpN": str(leg["n"]), "RevTolEvent": f"{bugs['bounds_s']['event']:.1f}",
          "RevThClock": f"{sz['clock_s']['golden']:.0f}", "RevThMoon": f"{sz['moon_as']['golden']:.0f}"}
    spec = (("clock_s", "Ephemeris clock", "\\,s", 0), ("moon_as", "Lunar longitude", "$''$", 0), ("sun_as", "Solar longitude", "$''$", 0), ("aya_as", AYA, "$''$", 0), ("alt_arcmin", "Altitude at sunrise", "$'$", 1), ("lon_arcmin", "Station longitude", "$'$", 1), ("lat_arcmin", "Station latitude", "$'$", 1))
    table("rev_thresholds.tex", "Smallest Constant Error That a 12-Day Suite Exposes With 95\\% Probability.", "tab:thresholds", "lrr", "Perturbed input & Golden (IMD) & Differential",
          [f"{t} & {sz[q]['golden']:.{d}f}{u} & {sz[q]['differential']:.{d}f}{u}" for q, t, u, d in spec], note="Property, metamorphic and structural checks missed every constant offset that was tried, because such offsets preserve the relations they test.")
    cohorts = [("Four core modules, tests before hardening", ast["pre_hardening_baseline_timeout60"]), ("Same modules, after survivor-guided tests", ast), ("Two modules, earlier held-out cohort", ast["held_out_unseen_modules"]), ("Four modules never targeted before", ast["fresh_untouched_modules"])]
    rows = []
    for t, d in cohorts:
        K, N, z = d["killed_count"], d["total_mutants"], 1.96
        p = K / N
        mid, hw = (p + z * z / 2 / N) / (1 + z * z / N), z * sqrt(p * (1 - p) / N + z * z / 4 / N / N) / (1 + z * z / N)
        late = d.get("timeout_count", d.get("killed_by_counts", {}).get("timeout", 0))
        rows.append(f"{t} & {K}/{N} & {100 * p:.1f} & $[{100 * (mid - hw):.1f}, {100 * (mid + hw):.1f}]$ & {late}")
    table("rev_mutation.tex", "Mutation Scores on the Current Source, With One 180\\,s Timeout for Every Cohort.", "tab:mutation", "lrrlr", "Cohort & Killed & Score (\\%) & 95\\% Wilson CI & Timeouts", rows,
          note="The intervals treat mutants as independent, which they are not, so they are descriptive. Each suite first had to pass on unmutated code.")
    score = lambda d: pct(d["killed_count"] / d["total_mutants"])
    m |= {"RevMutPre": score(cohorts[0][1]), "RevMutPost": score(ast), "RevMutHeld": score(cohorts[2][1]), "RevMutFresh": score(cohorts[3][1]), "RevMutFreshN": str(cohorts[3][1]["total_mutants"])}
    by_file = {Path(k).parent.name + "/" + Path(k).name: v for k, v in cohorts[3][1]["by_file"].items()}
    blind = by_file["uncertainty/analysis.py"]
    rest = [v for k, v in by_file.items() if k != "uncertainty/analysis.py"]
    m |= {"RevMutBlindKilled": str(blind["killed"]), "RevMutBlindN": str(blind["total"]), "RevMutRestKilled": str(sum(v["killed"] for v in rest)), "RevMutRestN": str(sum(v["total"] for v in rest))}


def attribution(m: dict[str, str]) -> dict:
    box, dev = load("e4_blackbox_attribution"), load("e4_blackbox_attribution_development")
    ids, fb, outs, im = box["identified_set"], box["forced_baselines"], box["outside_space"], box["imd_saka1946"]
    rows = []
    for n in ("1", "3", "10", "30"):
        i = ids[n]
        rows.append(f"{n} & {pct(i['factor_coverage'])} & {i['factor_wrong']}/{big(i['factors_reported'])} & {i['median_consistent']:.0f} & {outs[n]['empty']}/{outs['n_cases']} & "
                    + " & ".join(pct(fb[n][q]["factor_error_rate"]) for q in ("one factor at a time", "greedy descent", "best fit, forced")))
    table("rev_attribution.tex", f"Recovering the Configuration of an Independent Program From Its Printed Output ({box['n_cases']} Random Configurations, {big(box['n_configurations'])} Candidates, Fresh Random Seed).", "tab:attribution", "rrrrrrrr",
          " & \\multicolumn{4}{c}{Identified set (this work)} & \\multicolumn{3}{c}{Factor error rate when an answer is forced} \\\\\n\\cmidrule(lr){2-5}\\cmidrule(lr){6-8}\nDays & Factors reported & Wrong & Median set size & Foreign rejected & One at a time & Greedy & Best fit", rows, wide=True,
          note="``Foreign rejected'' counts programs whose convention lies outside the candidate space and for which the method answered that no admissible explanation exists. All methods received the same observations and the same candidate models.")
    m |= {"RevBoxN": str(box["n_cases"]), "RevBoxSpace": big(box["n_configurations"]), "RevBoxCovOne": pct(ids["1"]["factor_coverage"], 0), "RevBoxCov": pct(ids["30"]["factor_coverage"], 0), "RevBoxRep": big(ids["30"]["factors_reported"]),
          "RevBoxWrong": str(sum(v["factor_wrong"] for v in ids.values())), "RevBoxFull": str(ids["30"]["fully_identified"]), "RevBoxOut": str(outs["30"]["empty"]), "RevBoxOutN": str(outs["n_cases"]),
          "RevBoxBestOne": pct(fb["1"]["best fit, forced"]["factor_error_rate"], 0), "RevBoxBest": pct(fb["30"]["best fit, forced"]["factor_error_rate"]), "RevBoxOfat": pct(fb["30"]["one factor at a time"]["factor_error_rate"], 0),
          "RevBoxInst": pct(ids["30"]["coverage_by_factor"]["solar position instant"], 0), "RevDevExcl": str(dev["identified_set"]["30"]["truth_excluded"]), "RevDevWrong": str(sum(v["factor_wrong"] for v in dev["identified_set"].values())),
          "RevImdSetOne": str(im["1"]["n_consistent"]), "RevImdSetTen": str(im["10"]["n_consistent"]), "RevImdFull": next(n for n in ("1", "3", "10", "30", "90", "365") if im[n]["status"] == "identified")}
    return box


def supporting(m: dict[str, str]) -> None:
    unc, plat = load("e5_uncertainty_budget"), load("e7_cross_platform_fields")["engines"].values()
    S = unc["sunrise"]
    pick = [("IMD_Central_Station, June solstice", "Central Station, June"), ("Delhi, June solstice", "Delhi, June"), ("Chennai, December solstice", "Chennai, December"), ("Leh, June solstice", "Leh (3{,}500\\,m), June")]
    keys = [("station_coordinates_0.5arcmin", "Station coordinates, $\\pm0.5'$"), ("solar_semidiameter_annual", "Solar semidiameter, annual variation"), ("temperature_range", "Refraction, seasonal temperature range"),
            ("observer_height_0_10m_dip", "Observer height 0--10\\,m (horizon dip)"), ("combined_physical", "Combined physical uncertainty"), ("printing_to_one_minute", "Printing to one minute"), ("convention_47_vs_50_arcmin", "\\textit{Convention:} $47'$ or $50'$, not a random error")]
    table("rev_budget.tex", "Sunrise Uncertainty Budget in Seconds (Standard Uncertainties From Rectangular Input Ranges).", "tab:budget", "lrrrr", "Contribution & " + " & ".join(t for _, t in pick),
          [f"{t} & " + " & ".join(f"{S[p][q]:.1f}" for p, _ in pick) for q, t in keys], wide=True,
          note="Temperatures range from 5 to $45\\,^\\circ$C at the low stations and from $-15$ to $20\\,^\\circ$C at Leh. Refraction scales with pressure and temperature from $34'$ at 1010\\,hPa and $10\\,^\\circ$C.")
    r, d = unc["margin_risk"], S["Delhi, June solstice"]
    w = load("e7_workload_profile")["engines"]
    de, ae, sid = w["skyfield_de440s"], w["astronomy_engine_vsop"], w["siddhanta_exact"]
    m["RevPerfSentence"] = (f"For an identical workload of 30 days, one day takes about {sid['ms_per_day']:.1f}\\,ms with the classical engine, {ae['ms_per_day']:.0f}\\,ms with Astronomy Engine and {de['ms_per_day']:.0f}\\,ms with DE440. "
                            f"It needs some {de['positions_per_day']:.0f} positions and {de['altitudes_per_day']:.0f} altitudes of the Sun, which take {100 * (de['share_positions'] + de['share_altitude']):.0f}\\% of the DE440 time; hashing the records costs {de['hashing_ms_per_day']:.2f}\\,ms per day. Timings are from one machine and serve only to show where the time goes.")
    m |= {"RevUncCoord": f"{d['station_coordinates_0.5arcmin']:.1f}", "RevUncPhys": f"{d['combined_physical']:.0f}", "RevLehShift": f"{S['Leh, June solstice']['shift_from_sea_level_refraction']:.0f}",
          "RevRiskObs": str(r["observed_disagreements"]), "RevRiskPred": f"{r['predicted_disagreements']:.0f}", "RevRiskSet": str(r["instants_with_nonzero_risk"]), "RevRiskOut": str(r["disagreements_outside_risk_set"]),
          "RevPlatFields": big(sum(e["discrete_fields"] for e in plat)), "RevPlatLabels": str(sum(e["different_labels"] + e["different_timestamp_strings"] for e in plat)),
          "RevPlatTime": f"{max(e['max_time_difference_us'] for e in plat):.0f}", "RevPlatAngle": f"{max(e['max_angle_difference_uas'] for e in plat) * 1e4:.0f}\\times10^{{-4}}"}


def external(m: dict[str, str]) -> None:
    """Independent evidence for the three traditions, and the origin of the city tables."""
    ext, pan, city, bugs = load("e1_arya_external"), load("e1_pancanga"), load("e1_city_tables"), load("e3_real_defects")
    A, M, S = "arya_paksa_commentary_v1", "ardharatrike_paksa_v1", "saura_paksa_burgess_v1"
    ss, vak, eq, kkh = load("e1_classical_validation")["imd_surya_siddhanta_2024"][S], ext["vakyas_arcmin"], ext["khandakhadyaka_equations"], ext["khandakhadyaka_example_arcsec"]
    saura, midnight = pan["systems"][S], pan["systems"][M]
    worst = {k: max(v["mean_element_max_arcsec"].values()) for k, v in pan["systems"].items()}
    cal = lambda r, rule: f"{r['calendar'][rule]['intercalary_in_both']}/{r['calendar'][rule]['intercalary_pancanga']}"
    power = lambda x: f"${x * 1e5:.0f}\\times10^{{-5}}\\,''$"
    table("rev_traditions.tex", "Independent References for the Three Traditions. Bold Entries Test a Profile Against Its Own Tradition; the Others Show That the Reference Tells the Traditions Apart.", "tab:traditions",
          "p{8.4cm}lll", "Reference and quantity & \\textit{\\={A}rya} & \\textit{\\={A}rdhar\\={a}trika} & \\textit{Saura}", [
              "Mean Sun, Moon, apogee and node at noon, 21 March 499, for both systems of \\={A}ryabha\\d{t}a \\cite{shukla1976aryabhatiya, duke2008mean} & \\textbf{exact} & \\textbf{exact} & apogee $4.8^\\circ$ off",
              f"Moon sentences of Vararuci \\cite{{pai2025moon}}: true Moon, {ext['n_vakyas']} values to $1'$, rms error & \\textbf{{{vak[A]['rms']:.2f}$'$}} & {vak[M]['rms']:.2f}$'$ & {vak[S]['rms']:.2f}$'$",
              f"Corrections printed in the \\textit{{Kha\\d{{n}}\\d{{d}}akh\\={{a}}dyaka}} \\cite{{sengupta1934khandakhadyaka}}: values equal after rounding to $1'$ & {eq[A]['equal_after_rounding']}/12 & \\textbf{{{eq[M]['equal_after_rounding']}/12}} & {eq[S]['equal_after_rounding']}/12",
              f"P\\d{{r}}th\\={{u}}daka's worked example \\cite{{sengupta1934khandakhadyaka}}: mean Sun / Moon & --- & \\textbf{{{abs(kkh['sun']):.2f}$''$ / {abs(kkh['moon']):.2f}$''$}} & ---",
              f"IMD's \\textit{{S\\={{u}}rya-siddh\\={{a}}nta}} page \\cite{{imd2024rashtriyapanchang}}: mean Sun / Moon & --- & --- & \\textbf{{{abs(ss['sun']):.2f}$''$ / {abs(ss['moon']):.1f}$''$}}",
              f"\\textit{{Pancanga}} 3.14 \\cite{{yano2014pancanga}}: largest difference in any mean element, {pan['n_random_days']:,} days".replace(",000", "{,}000") + f" & --- & \\textbf{{{power(worst[M])}}} & \\textbf{{{power(worst[S])}}}",
              f"\\textit{{Pancanga}}: intercalary months 500--1900 in common, with our epicycles and apogee & --- & {cal(midnight, 'profile')} & {cal(saura, 'profile')}",
              f"\\textit{{Pancanga}}: the same, with its own simplified epicycles and apogee & --- & \\textbf{{{cal(midnight, 'same_rules')}}} & \\textbf{{{cal(saura, 'same_rules')}}}"], wide=True)
    ab, sep = city["ablation_missed"], city["separate_table"]
    lo, hi = city["clock_offset_allowed_s"]
    cov = bugs["covering_suites"]
    m |= {"RevVakN": str(ext["n_vakyas"]), "RevVakRms": f"{vak[A]['rms']:.2f}", "RevVakOther": f"{min(vak[M]['rms'], vak[S]['rms']):.1f}", "RevVakWithin": str(vak[A]["within_1_arcmin"]), "RevVakBest": f"{ext['best_epicycle_deg']:.2f}",
          "RevKkhEqual": str(eq[M]["equal_after_rounding"]), "RevKkhMax": f"{eq[M]['max_abs_arcmin']:.1f}", "RevKkhSun": f"{abs(kkh['sun']):.2f}", "RevKkhMoon": f"{abs(kkh['moon']):.2f}", "RevKkhApogee": f"{abs(kkh['moon_apogee']):.0f}", "RevKkhNode": f"{abs(kkh['moon_node']):.0f}",
          "RevPanDays": big(pan["n_random_days"]), "RevAlgRoot": f"{np.median([v['root method']['median_days'] for v in city['days_to_identify_algorithm'].values()]):.0f}", "RevAlgAll": f"{np.median([v['all factors']['median_days'] for v in city['days_to_identify_algorithm'].values()]):.0f}",
          "RevPanLun": big(saura["calendar"]["lunations"]), "RevPanMonthsSame": big(saura["calendar"]["lunations"] - saura["calendar"]["same_rules"]["different_lunations"]),
          "RevPanSaura": cal(saura, "profile"), "RevPanMid": cal(midnight, "profile"), "RevPanSunDiff": f"{saura['true_longitude']['profile']['sun_max_arcsec'] / 60:.1f}", "RevPanMidMoonDiff": f"{midnight['true_longitude']['profile']['moon_max_arcsec'] / 60:.1f}",
          "RevCityN": big(city["n"]), "RevCityExact": str(ab["exact root, DE440"]), "RevCityPara": str(ab["parabola, DE440"]), "RevCityFull": str(ab["parabola, textbook Sun"]), "RevCityLo": f"{lo:.3f}", "RevCityHi": f"{hi:.3f}",
          "RevCityNew": str(sep["new_n"] - sep["new_missed"]), "RevCityNewN": str(sep["new_n"]),
          "RevCovCases": str(len(cov["features"])), "RevCovReliable": str(cov["reliably_detected"]), "RevCovExp": f"{cov['expected_detected']:.1f}", "RevCovPlain": str(cov["reliably_detected_without_structural"]), "RevCovPlainExp": f"{cov['expected_detected_without_structural']:.1f}"}


def city_figure() -> None:
    from reproduce_city_tables import EVENTS, exact_times, parabola_times, textbook_sun

    from beyond_panchanga.astronomy import get_engine
    from beyond_panchanga.time.scales import gregorian_to_jd
    stations = json.loads((ROOT / "data/golden_vectors/imd_1947_1948_out_of_sample.json").read_text(encoding="utf-8"))["smrs_stations"]
    eng = get_engine("skyfield_de440s", ROOT)
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.6), sharey=True)
    for ax, (sign, key, centres), title in zip(axes, EVENTS, ("Sunrise, five cities", "Sunset, five cities")):
        for i, v in enumerate(stations.values()):
            jd0 = np.array([gregorian_to_jd(*map(int, r["gregorian_date"].split("-"))) for r in v["rows"]]) - 5.5 / 24
            lat, lon = v["printed_latitude_deg"], v["printed_longitude_deg"]
            exact = exact_times(eng, jd0, lat, lon, sign, 6.3 if sign < 0 else 18.2)
            book = parabola_times(textbook_sun, jd0, lat, lon, sign, centres)
            ax.plot(exact, (exact - np.array([r[key] for r in v["rows"]])) * 3600, ".", ms=1.8, color=BLUE, label="exact solution minus printed" if i == 0 else None)
            ax.plot(exact, (exact - book) * 3600, ".", ms=2.2, color=ORANGE, label="exact solution minus textbook algorithm" if i == 0 else None)
        ax.set_xlabel("Indian Standard Time (hours)")
        ax.set_title(title, fontsize=8.5)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(color="#e6e6e6", lw=0.6)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Difference (s)")
    axes[0].set_ylim(-60, 78)
    axes[0].legend(frameon=False, loc="upper left", markerscale=4, fontsize=7, ncol=1)
    fig.tight_layout()
    fig.savefig(FIG / "rev_city_tables.png", dpi=300)
    fig.savefig(FIG / "rev_city_tables.svg")
    plt.close(fig)


def figures(box: dict) -> None:
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": MUTED, "axes.linewidth": 0.6, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "axes.labelcolor": INK, "svg.hashsalt": "bp"})
    days = [1, 3, 10, 30]
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.5))
    cov = [100 * box["identified_set"][str(n)]["factor_coverage"] for n in days]
    axes[0].plot(range(4), cov, color=BLUE, lw=2, marker="o", ms=6)
    for i, v in enumerate(cov):
        axes[0].annotate(f"{v:.0f}%", (i, v), textcoords="offset points", xytext=(0, 7), ha="center")
    axes[0].set(ylim=(0, 112), ylabel="Factors reported (%)", title="Identified set: no reported factor is wrong")
    for key, label, col, mk in (("one factor at a time", "one factor at a time", AQUA, "s"), ("greedy descent", "greedy descent", ORANGE, "^"), ("best fit, forced", "best fit", BLUE, "o")):
        axes[1].plot(range(4), [100 * box["forced_baselines"][str(n)][key]["factor_error_rate"] for n in days], color=col, lw=2, marker=mk, ms=6, label=label)
    axes[1].set(ylim=(0, 55), ylabel="Factors wrong (%)", title="Methods that must always answer")
    axes[1].legend(frameon=False, loc="center right", bbox_to_anchor=(1.0, 0.6))
    for ax in axes:
        ax.set_xticks(range(4), [str(n) for n in days])
        ax.set_xlim(-0.25, 3.25)
        ax.set_xlabel("Days of printed output observed")
        ax.title.set_fontsize(8.5)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e6e6e6", lw=0.6)
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(FIG / "rev_attribution.png", dpi=300)
    fig.savefig(FIG / "rev_attribution.svg")
    plt.close(fig)

    from evaluate_saka1946_heldout import horizon_table

    from beyond_panchanga.astronomy import get_engine
    from beyond_panchanga.time.scales import gregorian_to_jd, load_benchmark_locations
    ref = json.loads((ROOT / "data/golden_vectors/imd_1946_heldout.json").read_text(encoding="utf-8"))["daily"][:365]
    jd0 = np.array([gregorian_to_jd(*map(int, d["gregorian_date"].split("-"))) for d in ref]) - 5.5 / 24
    loc, eng = load_benchmark_locations(ROOT)["IMD_Central_Station"], get_engine("skyfield_de440s", ROOT)
    fig, axes = plt.subplots(2, 3, figsize=(7.1, 3.3), sharex=True, sharey=True)
    for col, (name, title) in enumerate((("event", "Sun's place at the event"), ("local noon", "at local noon"), ("event + 5.5 h", "5.5 h after the event"))):
        for row, (sign, key, lab) in enumerate(((-1, "sunrise_ist_hours", "Sunrise"), (1, "sunset_ist_hours", "Sunset"))):
            ax = axes[row, col]
            ax.axhspan(-32.8, 27.2, color="#ececec", lw=0)
            ax.plot(np.arange(365), horizon_table(eng, jd0, loc.latitude_deg, loc.longitude_deg, sign, name) - np.array([d[key] for d in ref]) * 3600, ".", ms=2.4, color=BLUE)
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_xlim(0, 365)
            if row == 0:
                ax.set_title(title, fontsize=8.5)
            else:
                ax.set_xlabel("Day of Saka 1946")
            if col == 0:
                ax.set_ylabel(f"{lab}\nresidual (s)")
    fig.tight_layout()
    fig.savefig(FIG / "rev_sunrise_instant.png", dpi=300)
    fig.savefig(FIG / "rev_sunrise_instant.svg")
    plt.close(fig)


def write_all() -> int:
    macros: dict[str, str] = {}
    classical(macros)
    modern(macros)
    verification(macros)
    figures(attribution(macros))
    supporting(macros)
    external(macros)
    city_figure()
    assert all(k.isalpha() for k in macros), "LaTeX macro names may contain letters only"
    (GEN / "revision_numbers.tex").write_text(
        "% Generated by scripts/paper_revision_tables.py; do not edit by hand.\n" + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in macros.items()), encoding="utf-8")
    return len(macros)


if __name__ == "__main__":
    print(write_all(), "macros")
