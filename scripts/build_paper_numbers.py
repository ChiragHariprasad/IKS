"""Generate Paper-as-Code macros and supplementary LaTeX tables directly from artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEN_DIR = ROOT / "manuscript" / "generated"


def _fmt_float(val: float, dec: int = 2) -> str:
    return f"{val:.{dec}f}"


def _fmt_pct(val: float, dec: int = 1) -> str:
    return f"{val * 100.0:.{dec}f}\\%"


def _macro(name: str, value: str) -> str:
    return f"\\newcommand{{\\{name}}}{{{value}}}"


def build_all() -> dict[str, str]:
    GEN_DIR.mkdir(parents=True, exist_ok=True)
    summary = json.loads((ROOT / "results" / "processed" / "all_experiments_summary.json").read_text(encoding="utf-8"))
    dut = json.loads((ROOT / "data" / "eop" / "dut1_window.json").read_text(encoding="utf-8"))
    ast_path = ROOT / "results" / "processed" / "ast_mutation_report.json"
    ast_rep = json.loads(ast_path.read_text(encoding="utf-8")) if ast_path.exists() else {}
    comp_df = pd.read_csv(ROOT / "research" / "source_register" / "profile_completeness.csv")

    e1 = summary["E1"]
    e2 = summary["E2"]
    e3 = summary["E3"]
    e4 = summary["E4"]
    e5 = summary["E5"]
    e6 = summary["E6"]
    e7 = summary["E7"]
    rr = e1["residual_reports"]
    srs = e1["sunrise_sunset_systematics"]
    sw = e1["event_matching_sweep"]
    ing = e1["ingress_baselines"]["models"]
    ing_by_id = {m["model_id"]: m for m in ing}
    ts_by_h = {t["hypothesis"]: t for t in e1["timestamp_hypothesis_test"]}
    hor = e2["jpl_horizons_daily_validation"]
    hsub = hor["eop_coverage_subsets"]
    ang = e2["angular_residuals_365d_de440_vs_vsop"]
    ae_int = e2["ae_internals_audit"]

    # Find GUM solstice cities & stress test
    gum_10 = [g for g in e5["gum_city_sensitivities"] if g.get("coord_box_arcmin") == 1.0]
    gum_05 = [g for g in e5["gum_city_sensitivities"] if g.get("coord_box_arcmin") == 0.5]
    delhi_jun_10 = next(g for g in gum_10 if g["date_iso"] == "2026-06-21" and "Delhi" in g["case_id"])
    delhi_jun_05 = next(g for g in gum_05 if g["date_iso"] == "2026-06-21" and "Delhi" in g["case_id"])
    chen_jun_10 = next(g for g in gum_10 if g["date_iso"] == "2026-06-21" and "Chennai" in g["case_id"])
    cent_jun_10 = next(g for g in gum_10 if g["date_iso"] == "2026-06-21" and "Central" in g["case_id"])
    stress = e5["high_latitude_stress_test"]
    mc_diffs = [abs(g["mc_sigma_seconds"] - g["half_width_seconds"]) for g in gum_10 if g.get("mc_sigma_seconds") is not None]
    saura_var = next(h for h in e5["historical_discrete_variants"] if "saura" in h["case_id"] and abs(h["nominal_value"]) > 1e-6)
    ard_var = next(h for h in e5["historical_discrete_variants"] if "ardharatrike" in h["case_id"] and abs(h["nominal_value"]) > 1e-6)
    sunrise_var = next(s for s in e5["sunrise_convention_shifts"] if abs(s["nominal_value"]) > 1e-6)

    # Generic & strict profile metrics
    gen_row = comp_df[comp_df["profile_id"] == "modern_de440_generic_0833_v1"].iloc[0]
    strict_row = comp_df[comp_df["profile_id"] == "arya_paksa_strict_v1"].iloc[0]

    # McNemar exact
    mcn = e3["mcnemar_exact"]
    ex_m = e3["ablations"]["example_only"]
    hyb_m = e3["ablations"]["hybrid_full"]
    of_m = e3["ablations"]["oracle_free"]
    md_m = e3["ablations"]["minus_differential"]
    ma_m = e3["ablations"]["minus_alignment"]

    # E7 benchmarks & cross-OS WSL2 comparison
    b7 = {b["engine_id"]: b for b in e7["benchmarks"]}
    cos = e7["cross_os_wsl_linux_comparison"]["per_engine"]
    triage = ast_rep.get("survivor_triage_counts", {})
    equiv_only = int(triage.get("equivalent_or_boundary_tie", 0))
    guard_only = int(triage.get("unexercised_branch_or_defensive_guard", 0))
    test_gaps = int(triage.get("test_or_oracle_gap", 0)) + int(triage.get("oracle_precision_or_test_gap", 0))
    ast_by_file = ast_rep.get("by_file", {})

    yd = e1["yoga_diagnostics"]
    y_sp = yd["imd_1arcsec_spline_vs_printed_yoga"]
    y_de = yd["de440s_minus_imd_spline_yoga_s"]
    y_alt = yd["alternative_ayanamsa_hypotheses"]
    dl = e1["daily_longitude_diagnostics"]
    dl_de_sun = dl["de440s_minus_imd_sun"]
    dl_de_moon = dl["de440s_minus_imd_moon"]
    dl_h_sun = dl["horizons_de441_minus_imd_sun"]
    dl_h_moon = dl["horizons_de441_minus_imd_moon"]
    sh = e1["sunrise_hypotheses_and_metros"]
    sh_c = sh["central_hypotheses"]
    sh_m = sh["metro_4cities_sunrise"]
    out_path = ROOT / "results" / "processed" / "e1_lunar_outliers.json"
    out_rep = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {"outliers": []}
    out_rows = out_rep.get("outliers", [])
    ae_seas = e2["ae_sun_horizon_seasonal_regression"]
    u_layers = e3["unique_detections_by_layer"]
    u_unseen = e3["out_of_sample_unseen_dates_fpr"]
    stress_diff_pct = abs(stress["mc_sigma_seconds"] - stress["half_width_seconds"]) / stress["half_width_seconds"]
    oos = dl.get("nirlon_0_0001arcsec_saka1947_1948", {})
    oos47_m = oos.get("pre_anchor_saka1947_moon", {})
    oos47_s = oos.get("pre_anchor_saka1947_sun", {})
    oos48_m = oos.get("in_sample_saka1948_moon", {})
    oos48_s = oos.get("in_sample_saka1948_sun", {})
    ext = e1.get("external_baselines", {})
    sw_lah = ext.get("swisseph_se_sidm_lahiri", {})
    sw_tc = ext.get("swisseph_se_sidm_true_citra", {})
    ae_ext = ext.get("astronomy_engine_aligned_vsop_ile54", {})
    nll = out_rep.get("nll_shift_jitter_models", {})
    psp = out_rep.get("perigee_spearman_tests", {})
    smrs_oos = sh.get("smrs_out_of_sample_50am", {})
    o_ho = e4["outcomes_4way_heldout"]
    o_ra = e4["real_almanac_outcomes_4way"]

    macros = [
        "% Auto-generated by scripts/build_paper_numbers.py — do not hand-edit.",
        _macro("NumImdDays", str(e1["imd_daily_count"])),
        _macro("NumDutStartS", f"{dut['dut1_on_2026_03_22_s']:+.3f}"),
        _macro("NumDutMinS", f"{dut['dut1_min_s']:+.3f}"),
        _macro("NumDutMaxS", f"{dut['dut1_max_s']:+.3f}"),
        _macro("NumDtMinS", f"{dut['dT_min_s']:.2f}"),
        _macro("NumDtMaxS", f"{dut['dT_max_s']:.2f}"),
        _macro("NumIersMeasuredDays", str(dut["status_counts"]["I"])),
        _macro("NumIersPredDays", str(dut["status_counts"]["P"])),
        _macro("NumTithiMatched", str(rr["tithi"]["n"])),
        _macro("NumNakMatched", str(rr["nakshatra"]["n"])),
        _macro("NumYogaMatched", str(rr["yoga"]["n"])),
        _macro("NumSunriseMatched", str(rr["sunrise"]["n"])),
        _macro("NumTithiEventsTot", str(sw["tithi"]["table_events_total"])),
        _macro("NumNakEventsTot", str(sw["nakshatra"]["table_events_total"])),
        _macro("NumYogaEventsTot", str(sw["yoga"]["table_events_total"])),
        _macro("NumTithiMaeS", _fmt_float(rr["tithi"]["mae_s"])),
        _macro("NumTithiCiLoS", _fmt_float(rr["tithi"]["mae_ci95"][0])),
        _macro("NumTithiCiHiS", _fmt_float(rr["tithi"]["mae_ci95"][1])),
        _macro("NumTithiMeanS", f"{rr['tithi']['signed_mean_s']:+.2f}"),
        _macro("NumTithiSdS", _fmt_float(rr["tithi"]["sd_s"])),
        _macro("NumTithiPninefiveS", _fmt_float(rr["tithi"]["p95_abs_s"])),
        _macro("NumTithiMaxS", _fmt_float(rr["tithi"]["max_abs_s"])),
        _macro("NumTithiGtThirtyN", str(rr["tithi"]["n_exceed_30s"])),
        _macro("NumTithiGtThirtyPct", _fmt_pct(rr["tithi"]["frac_exceed_30s"], 1)),
        _macro("NumNakMaeS", _fmt_float(rr["nakshatra"]["mae_s"])),
        _macro("NumNakMeanS", f"{rr['nakshatra']['signed_mean_s']:+.2f}"),
        _macro("NumNakSdS", _fmt_float(rr["nakshatra"]["sd_s"])),
        _macro("NumNakMaxS", _fmt_float(rr["nakshatra"]["max_abs_s"])),
        _macro("NumNakGtThirtyN", str(rr["nakshatra"]["n_exceed_30s"])),
        _macro("NumYogaMaeS", _fmt_float(rr["yoga"]["mae_s"])),
        _macro("NumYogaMeanS", f"{rr['yoga']['signed_mean_s']:+.2f}"),
        _macro("NumYogaSdS", _fmt_float(rr["yoga"]["sd_s"])),
        _macro("NumYogaMaxS", _fmt_float(rr["yoga"]["max_abs_s"])),
        _macro("NumYogaGtThirtyN", str(rr["yoga"]["n_exceed_30s"])),
        _macro("NumSunriseMaeS", _fmt_float(rr["sunrise"]["mae_s"])),
        _macro("NumSunriseMeanS", f"{rr['sunrise']['signed_mean_s']:+.2f}"),
        _macro("NumSunriseSdS", _fmt_float(rr["sunrise"]["sd_s"])),
        _macro("NumSunrisePninefiveS", _fmt_float(rr["sunrise"]["p95_abs_s"])),
        _macro("NumSunriseMaxS", _fmt_float(rr["sunrise"]["max_abs_s"])),
        _macro("NumSunriseGtThirtyN", str(rr["sunrise"]["n_exceed_30s"])),
        _macro("NumSunriseGtThirtyPct", _fmt_pct(rr["sunrise"]["frac_exceed_30s"], 1)),
        _macro("NumSunriseHarmSdS", _fmt_float(srs["sunrise_harmonic_resid_sd_s"])),
        _macro("NumSunriseHarmMaeS", _fmt_float(srs["sunrise_harmonic_resid_mae_s"])),
        _macro("NumSunriseHarmGtThirtyN", str(srs["sunrise_harmonic_resid_n_exceed_30s"])),
        _macro("NumSunsetMeanS", f"{srs['sunset_signed_mean_s']:+.2f}"),
        _macro("NumSunsetSdS", _fmt_float(srs["sunset_sd_s"])),
        _macro("NumSunsetMaeS", _fmt_float(srs["sunset_mae_s"])),
        _macro("NumSunsetGtThirtyN", str(srs["sunset_n_exceed_30s"])),
        _macro("NumCorrDeclR", _fmt_float(srs["corr_half_duration_residual_vs_12h_decl_change"], 3)),
        _macro("NumCorrEotR", _fmt_float(srs["corr_midpoint_residual_vs_12h_eot_change"], 3)),
        _macro("NumTithiLabelRawPct", _fmt_pct(e1["tithi_label_agreement_rate_raw"], 2)),
        _macro("NumTithiLabelFixPct", _fmt_pct(e1["tithi_label_agreement_rate"], 1)),
        _macro("NumTransitCount", str(e1["solar_transit_count"])),
        _macro("NumTransitEqFiveMaeS", _fmt_float(ing_by_id["imd_variable_eq5"]["mae_s"])),
        _macro("NumTransitEqFiveMaxS", _fmt_float(ing_by_id["imd_variable_eq5"]["max_abs_s"])),
        _macro("NumTransitNoNutMaeS", _fmt_float(ing_by_id["lieske_from_24_13_30"]["mae_s"])),
        _macro("NumTransitMeanAnchorMaeS", _fmt_float(ing_by_id["mean_anchored_24_13_24"]["mae_s"])),
        _macro("NumTransitSahaMaeS", _fmt_float(ing_by_id["saha_1956_lieske_mean"]["mae_s"])),
        _macro("NumTransitLinJtwoMaeS", _fmt_float(ing_by_id["linear_chitrapaksa_j2000"]["mae_s"])),
        _macro("NumTransitFrozenMaeS", _fmt_float(ing_by_id["frozen_24_13_30"]["mae_s"])),
        _macro("NumTransitImpliedAyaOffsetAs", f"{ing_by_id['imd_variable_eq5']['implied_ayanamsa_offset_arcsec']:+.2f}"),
        _macro("NumTransitImpliedAyaSeAs", _fmt_float(ing_by_id["imd_variable_eq5"]["implied_ayanamsa_se_arcsec"], 2)),
        _macro("NumDeSunTtMaeAs", _fmt_float(e1["de440_0h_tt_sun_mae_arcsec"], 3)),
        _macro("NumDeSunTtMaxAs", _fmt_float(e1["de440_0h_tt_sun_max_arcsec"], 3)),
        _macro("NumDeMoonTtMaeAs", _fmt_float(e1["de440_0h_tt_moon_mae_arcsec"], 3)),
        _macro("NumDeMoonTtMaxAs", _fmt_float(e1["de440_0h_tt_moon_max_arcsec"], 3)),
        _macro("NumDeMoonTtBiasAs", f"{e1['de440_0h_tt_moon_bias_arcsec']:+.3f}"),
        _macro("NumDeMoonUtBiasAs", f"{e1['de440_0h_ut_moon_bias_arcsec']:+.3f}"),
        _macro("NumDeMoonIstFiveTwoNineMaeAs", _fmt_float(ts_by_h["05:29:00 IST"]["moon_mae_arcsec"], 3)),
        _macro("NumAeSunTtMaeAs", _fmt_float(e1["vsop_0h_tt_sun_mae_arcsec"], 3)),
        _macro("NumAeMoonTtMaeAs", _fmt_float(e1["vsop_0h_tt_moon_mae_arcsec"], 3)),
        # E2 & Horizons
        _macro("NumHorDeSunMaeAs", _fmt_float(hor["de440s_vs_horizons_sun_mae_arcsec"], 3)),
        _macro("NumHorDeMoonMaeAs", _fmt_float(hor["de440s_vs_horizons_moon_mae_arcsec"], 3)),
        _macro("NumHorDeMaxAs", _fmt_float(max(hor["de440s_vs_horizons_sun_max_arcsec"], hor["de440s_vs_horizons_moon_max_arcsec"]), 3)),
        _macro("NumHorAeSunMaeAs", _fmt_float(hor["ae_vs_horizons_sun_mae_arcsec"], 3)),
        _macro("NumHorAeSunPninefiveAs", _fmt_float(hor["ae_vs_horizons_sun_p95_arcsec"], 3)),
        _macro("NumHorAeSunMaxAs", _fmt_float(hor["ae_vs_horizons_sun_max_arcsec"], 3)),
        _macro("NumHorAeMoonMaeAs", _fmt_float(hor["ae_vs_horizons_moon_mae_arcsec"], 3)),
        _macro("NumHorAeMoonPninefiveAs", _fmt_float(hor["ae_vs_horizons_moon_p95_arcsec"], 3)),
        _macro("NumHorAeMoonMaxAs", _fmt_float(hor["ae_vs_horizons_moon_max_arcsec"], 3)),
        _macro("NumHorMeasuredN", str(hsub["measured"]["n_epochs"])),
        _macro("NumHorPredN", str(hsub["predicted"]["n_epochs"])),
        _macro("NumHorHeldN", str(hsub["held_out_beyond_eop"]["n_epochs"])),
        _macro("NumEtwoDays", str(e2["n_days"])),
        _macro("NumEtwoRawDisagreePct", _fmt_pct(e2["raw_categorical_disagreement_rate"], 2)),
        _macro("NumEtwoAlignedDisagreePct", _fmt_pct(e2["aligned_unexplained_discrepancy_rate"], 2)),
        _macro("NumEtwoKrishnaDays", str(e2["krishna_paksha_days_in_sample"])),
        _macro("NumEtwoTithiBoundaryMaeS", _fmt_float(e2["tithi_boundary_diff_mae_sec"], 2)),
        _macro("NumEtwoSunriseDiffS", _fmt_float(e2["sunrise_diff_aligned_mae_sec"], 3)),
        _macro("NumUtThreeSixFiveSunMaeAs", _fmt_float(ang["sun_trop_mae_arcsec"], 3)),
        _macro("NumUtThreeSixFiveMoonMaeAs", _fmt_float(ang["moon_trop_ut_mae_arcsec"], 3)),
        _macro("NumUtThreeSixFiveMoonMaxAs", _fmt_float(ang["moon_trop_ut_max_arcsec"], 3)),
        _macro("NumTtThreeSixFiveMoonMaeAs", _fmt_float(ang["moon_trop_tt_mae_arcsec"], 3)),
        _macro("NumTtThreeSixFiveMoonMaxAs", _fmt_float(ang["moon_trop_tt_max_arcsec"], 3)),
        _macro("NumAeDtMinS", _fmt_float(ae_int["ae_delta_t_min_s"], 2)),
        _macro("NumAeDtMaxS", _fmt_float(ae_int["ae_delta_t_max_s"], 2)),
        _macro("NumAeFiveTermNutMaeAs", _fmt_float(ae_int["ae_5term_vs_sf_77term_dpsi_arcsec"]["mae"], 4)),
        _macro("NumAeFiveTermNutMaxAs", _fmt_float(ae_int["ae_5term_vs_sf_77term_dpsi_arcsec"]["max"], 4)),
        # E3 & AST
        _macro("NumEthreeCasesTot", str(e3["total_cases"])),
        _macro("NumEthreeFaultsTot", str(e3["seeded_defects_count"])),
        _macro("NumEthreeDetectableN", str(e3["detectable_defects_count"])),
        _macro("NumEthreeEquivN", str(e3["equivalent_mutants_count"])),
        _macro("NumEthreeLegitN", str(e3["legitimate_variations_count"])),
        _macro("NumExRecall", _fmt_float(ex_m["recall"], 3)),
        _macro("NumExFone", _fmt_float(ex_m["f1"], 3)),
        _macro("NumExFpr", _fmt_float(ex_m["fpr_legit"], 3)),
        _macro("NumExTp", str(ex_m["tp"])),
        _macro("NumExFp", str(ex_m["fp"])),
        _macro("NumHybDetRecall", _fmt_float(hyb_m["recall"], 3)),
        _macro("NumHybRawRecall", _fmt_float(hyb_m["recall_incl_equivalent"], 3)),
        _macro("NumHybFone", _fmt_float(hyb_m["f1"], 3)),
        _macro("NumHybFpr", _fmt_float(hyb_m["fpr_legit"], 3)),
        _macro("NumHybTp", str(hyb_m["tp"])),
        _macro("NumHybFp", str(hyb_m["fp"])),
        _macro("NumHybMcnemarP", f"{mcn['p_value_two_sided']:.4f}"),
        _macro("NumOracleFreeRecall", _fmt_float(of_m["recall"], 3)),
        _macro("NumOracleFreeTp", str(of_m["tp"])),
        _macro("NumMinusDiffRecall", _fmt_float(md_m["recall"], 3)),
        _macro("NumMinusAlignFpr", _fmt_float(ma_m["fpr_legit"], 3)),
        _macro("NumAstTotalMutants", str(ast_rep.get("total_mutants", 0))),
        _macro("NumAstKilled", str(ast_rep.get("killed_count", 0))),
        _macro("NumAstSurvived", str(ast_rep.get("survived_count", 0))),
        _macro("NumAstScorePct", _fmt_pct(ast_rep.get("raw_mutation_score", 0.0), 1)),
        _macro("NumAstAdjScorePct", _fmt_pct(ast_rep.get("adjusted_non_equivalent_score", 0.0), 1)),
        _macro("NumAstEquivDeadN", str(ast_rep.get("equivalent_or_dead_count", equiv_only + guard_only))),
        _macro("NumAstEquivOnlyN", str(equiv_only)),
        _macro("NumAstGuardOnlyN", str(guard_only)),
        _macro("NumAstTestGapN", str(test_gaps)),
        _macro("NumAstSidScorePct", _fmt_pct(ast_by_file.get("src/beyond_panchanga/astronomy/siddhanta.py", {}).get("score", 0.0), 1)),
        _macro("NumAstSolverScorePct", _fmt_pct(ast_by_file.get("src/beyond_panchanga/events/solver.py", {}).get("score", 0.0), 1)),
        _macro("NumAstAssignScorePct", _fmt_pct(ast_by_file.get("src/beyond_panchanga/calendar/assignment.py", {}).get("score", 0.0), 1)),
        _macro("NumAstSiderealScorePct", _fmt_pct(ast_by_file.get("src/beyond_panchanga/coordinates/sidereal.py", {}).get("score", 0.0), 1)),
        # Quantization NLL shift/jitter, full-sample perigee Spearman, +5.5h solar scan, Saka 1947 OOS, External Baselines
        _macro("NumNllTithiShiftS", f"{nll.get('tithi', {}).get('shift_s', 0.0):+.2f}"),
        _macro("NumNllTithiJitterS", _fmt_float(nll.get("tithi", {}).get("jitter_sd_s", 0.0), 2)),
        _macro("NumNllTithiP", f"{nll.get('tithi', {}).get('p_shift', 1.0):.5f}"),
        _macro("NumNllNakShiftS", f"{nll.get('nakshatra', {}).get('shift_s', 0.0):+.2f}"),
        _macro("NumNllNakJitterS", _fmt_float(nll.get("nakshatra", {}).get("jitter_sd_s", 0.0), 2)),
        _macro("NumNllNakP", f"{nll.get('nakshatra', {}).get('p_shift', 1.0):.5f}"),
        _macro("NumNllYogaShiftS", f"{nll.get('yoga', {}).get('shift_s', 0.0):+.2f}"),
        _macro("NumNllYogaJitterS", _fmt_float(nll.get("yoga", {}).get("jitter_sd_s", 0.0), 2)),
        _macro("NumNllSrBaseJitterS", _fmt_float(nll.get("sunrise", {}).get("jitter_sd_s", 0.0), 2)),
        _macro("NumNllSsBaseJitterS", _fmt_float(nll.get("sunset", {}).get("jitter_sd_s", 0.0), 2)),
        _macro("NumPerigeeCombN", str(psp.get("combined", {}).get("n", 704))),
        _macro("NumPerigeeCombAbsR", f"{psp.get('combined', {}).get('spearman_dist_vs_abs_r', 0.0):+.4f}"),
        _macro("NumPerigeeCombAbsP", f"{psp.get('combined', {}).get('spearman_dist_vs_abs_p', 1.0):.3f}"),
        _macro("NumPerigeeNakAbsP", f"{psp.get('nakshatra', {}).get('spearman_dist_vs_abs_p', 1.0):.3f}"),
        _macro("NumPerigeeTithiAbsP", f"{psp.get('tithi', {}).get('spearman_dist_vs_abs_p', 1.0):.3f}"),
        _macro("NumSrDhFiveMeanS", f"{sh_c.get('dh_plus_5_5h_ist_as_ut_sr', {}).get('mean_s', 0.0):+.2f}"),
        _macro("NumSrDhFiveSdS", _fmt_float(sh_c.get("dh_plus_5_5h_ist_as_ut_sr", {}).get("sd_s", 0.0), 2)),
        _macro("NumSrDhFiveGtThirtyN", str(sh_c.get("dh_plus_5_5h_ist_as_ut_sr", {}).get("n_exceed_30s", 0))),
        _macro("NumSrDhFiveJitterS", _fmt_float(sh_c.get("dh_plus_5_5h_ist_as_ut_sr", {}).get("jitter_sd_s", 0.0), 3)),
        _macro("NumSsDhFiveMeanS", f"{sh_c.get('dh_plus_5_5h_ist_as_ut_ss', {}).get('mean_s', 0.0):+.2f}"),
        _macro("NumSsDhFiveSdS", _fmt_float(sh_c.get("dh_plus_5_5h_ist_as_ut_ss", {}).get("sd_s", 0.0), 2)),
        _macro("NumSsDhFiveGtThirtyN", str(sh_c.get("dh_plus_5_5h_ist_as_ut_ss", {}).get("n_exceed_30s", 0))),
        _macro("NumSsDhFiveJitterS", _fmt_float(sh_c.get("dh_plus_5_5h_ist_as_ut_ss", {}).get("jitter_sd_s", 0.0), 3)),
        _macro("NumHalfDurSlope", f"{srs.get('half_duration_slope_s_per_deg', 0.0):+.1f}"),
        _macro("NumMidpointSlope", f"{srs.get('midpoint_slope_s_per_min', 0.0):+.1f}"),
        _macro("NumOosFortySevenN", str(oos47_m.get("n", 83))),
        _macro("NumOosFortySevenMoonMaeAs", _fmt_float(oos47_m.get("mae_arcsec", 0.0), 4)),
        _macro("NumOosFortySevenMoonMeanAs", f"{oos47_m.get('mean_arcsec', 0.0):+.4f}"),
        _macro("NumOosFortySevenSunMeanAs", f"{oos47_s.get('mean_arcsec', 0.0):+.4f}"),
        _macro("NumOosFortyEightN", str(oos48_m.get("n", 285))),
        _macro("NumOosFortyEightMoonMaeAs", _fmt_float(oos48_m.get("mae_arcsec", 0.0), 4)),
        _macro("NumOosFortyEightSunMeanAs", f"{oos48_s.get('mean_arcsec', 0.0):+.4f}"),
        _macro("NumReanchorMoonResidAs", f"{oos.get('moon_resid_after_sun_reanchor_arcsec', 0.0):+.3f}"),
        _macro("NumSmrsPreKolkataMeanS", f"{smrs_oos.get('Kolkata', {}).get('saka1947_n97_mean_s', 0.0):+.2f}"),
        _macro("NumSmrsInKolkataMeanS", f"{smrs_oos.get('Kolkata', {}).get('saka1948_n285_mean_s', 0.0):+.2f}"),
        _macro("NumSwLahAyaOffsetAs", f"{sw_lah.get('longitudes_0h_tt', {}).get('ayanamsa_minus_imd_eq5_mean_arcsec', 0.0):+.2f}"),
        _macro("NumSwLahSunMaeAs", _fmt_float(sw_lah.get("longitudes_0h_tt", {}).get("sun_1arcsec_mae_arcsec", 0.0), 2)),
        _macro("NumSwLahMoonMaeAs", _fmt_float(sw_lah.get("longitudes_0h_tt", {}).get("moon_1arcsec_mae_arcsec", 0.0), 2)),
        _macro("NumSwLahTithiMaeS", _fmt_float(sw_lah.get("tithi_events", {}).get("mae_s", 0.0), 2)),
        _macro("NumSwLahNakMaeS", _fmt_float(sw_lah.get("nakshatra_events", {}).get("mae_s", 0.0), 2)),
        _macro("NumSwLahNakGtThirtyN", str(sw_lah.get("nakshatra_events", {}).get("n_exceed_30s", 0))),
        _macro("NumSwLahYogaMaeS", _fmt_float(sw_lah.get("yoga_events", {}).get("mae_s", 0.0), 2)),
        _macro("NumSwLahYogaGtThirtyN", str(sw_lah.get("yoga_events", {}).get("n_exceed_30s", 0))),
        _macro("NumSwTrueCitraSunMaeAs", _fmt_float(sw_tc.get("longitudes_0h_tt", {}).get("sun_1arcsec_mae_arcsec", 0.0), 2)),
        _macro("NumAeExtTithiMaeS", _fmt_float(ae_ext.get("tithi_events", {}).get("mae_s", 0.0), 2)),
        _macro("NumAeExtNakMaeS", _fmt_float(ae_ext.get("nakshatra_events", {}).get("mae_s", 0.0), 2)),
        _macro("NumAeExtYogaMaeS", _fmt_float(ae_ext.get("yoga_events", {}).get("mae_s", 0.0), 2)),
        _macro("NumEthreeUniqueDiffN", str(len(u_layers["minus_differential"]["unique_defects_missed"]))),
        _macro("NumEthreeUniqueAlignN", str(len(u_layers["minus_alignment"]["unique_legit_false_positives"]))),
        _macro("NumEthreeUnseenDatesN", str(u_unseen["n_dates"])),
        _macro("NumEthreeUnseenFpN", str(u_unseen["fp_count"])),
        _macro("NumEthreeUnseenFpr", _fmt_float(u_unseen["fpr"], 3)),
        _macro("NumTolMoonTtRmsAs", _fmt_float(ang["moon_trop_tt_rms_arcsec"], 3)),
        _macro("NumTolSunTtRmsAs", _fmt_float(ang["sun_trop_tt_rms_arcsec"], 3)),
        _macro("NumIersBulBDays", str(dut["bulletin_b_final_days"])),
        _macro("NumIersRapidOnlyDays", str(dut["bulletin_a_rapid_only_days"])),
        _macro("NumIersLastBulBDate", str(dut["last_bulletin_b_date"])),
        _macro("NumEopSnapshotDate", str(dut["snapshot_date_iso"])),
        _macro("NumAeVersion", str(ae_int["astronomy_engine_version"])),
        _macro("NumAePyShaShort", str(ae_int["astronomy_py_sha256"][:12])),
        _macro("NumSkyfieldVersion", str(ae_int["skyfield_version"])),
        _macro("NumAeHorSeasonRSq", _fmt_float(ae_seas["r_squared"], 3)),
        _macro("NumAeHorMeasMeanAs", f"{ae_seas['subset_signed_means_arcsec']['measured_0_256']:+.3f}"),
        _macro("NumAeHorPredMeanAs", f"{ae_seas['subset_signed_means_arcsec']['predicted_256_343']:+.3f}"),
        _macro("NumAeHorBeyondMeanAs", f"{ae_seas['subset_signed_means_arcsec']['beyond_343_365']:+.3f}"),
        _macro("NumYogaSplineN", str(y_sp["n"])),
        _macro("NumYogaSplineMeanS", f"{y_sp['mean_s']:+.2f}"),
        _macro("NumYogaSplineSeS", _fmt_float(y_sp["se_s"], 2)),
        _macro("NumYogaSplineSdS", _fmt_float(y_sp["sd_s"], 2)),
        _macro("NumYogaSplineGtThirtyN", str(y_sp["n_exceed_30s"])),
        _macro("NumYogaDeSplineDiffS", f"{y_de['mean_s']:+.2f}"),
        _macro("NumYogaDeSplineSdS", _fmt_float(y_de["sd_s"], 2)),
        _macro("NumYogaDayMeanS", f"{yd['diurnal_mean_s']['day_lt_18h']:+.2f}"),
        _macro("NumYogaNightMeanS", f"{yd['diurnal_mean_s']['night_ge_18h']:+.2f}"),
        _macro("NumYogaAltMeanNoNutS", f"{y_alt['mean_24_13_24_plus_dP_no_nut']['mean_s']:+.2f}"),
        _macro("NumYogaAltMeanNoNutGtThirty", str(y_alt["mean_24_13_24_plus_dP_no_nut"]["n_exceed_30s"])),
        _macro("NumYogaAltTrueNoNutS", f"{y_alt['true_24_13_30_plus_dP_no_nut']['mean_s']:+.2f}"),
        _macro("NumYogaAltTrueNoNutGtThirty", str(y_alt["true_24_13_30_plus_dP_no_nut"]["n_exceed_30s"])),
        _macro("NumYogaAltFixedThreeS", f"{y_alt['fixed_24_13_30']['mean_s']:+.2f}"),
        _macro("NumYogaAltFixedTwoS", f"{y_alt['fixed_24_13_24']['mean_s']:+.2f}"),
        _macro("NumDeSunTtSignedAs", f"{dl_de_sun['signed_mean_arcsec']:+.3f}"),
        _macro("NumDeSunTtSdAs", _fmt_float(dl_de_sun["sd_arcsec"], 3)),
        _macro("NumDeSunTtGtHalfN", str(dl_de_sun["n_exceed_0_5_arcsec"])),
        _macro("NumDeSunTtGtHalfPct", _fmt_pct(dl_de_sun["frac_exceed_0_5_arcsec"], 1)),
        _macro("NumDeSunTtHarmSdAs", _fmt_float(dl_de_sun["harmonic_resid_sd_arcsec"], 3)),
        _macro("NumDeMoonTtSignedAs", f"{dl_de_moon['signed_mean_arcsec']:+.3f}"),
        _macro("NumDeMoonTtSdAs", _fmt_float(dl_de_moon["sd_arcsec"], 3)),
        _macro("NumDeMoonTtGtHalfN", str(dl_de_moon["n_exceed_0_5_arcsec"])),
        _macro("NumHorDailySunSignedAs", f"{dl_h_sun['signed_mean_arcsec']:+.3f}"),
        _macro("NumHorDailySunGtHalfN", str(dl_h_sun["n_exceed_0_5_arcsec"])),
        _macro("NumHorDailySunGtHalfPct", _fmt_pct(dl_h_sun["frac_exceed_0_5_arcsec"], 1)),
        _macro("NumHorDailyMoonSignedAs", f"{dl_h_moon['signed_mean_arcsec']:+.3f}"),
        _macro("NumHorDailyMoonGtHalfN", str(dl_h_moon["n_exceed_0_5_arcsec"])),
        _macro("NumSunriseClosedNoonSdS", _fmt_float(sh_c["closed_form_noon_12h_ist"]["sd_s"], 2)),
        _macro("NumSunriseClosedNoonGtThirtyN", str(sh_c["closed_form_noon_12h_ist"]["n_exceed_30s"])),
        _macro("NumSunriseMetroChennaiFiftyMeanS", f"{sh_m['Chennai']['sr_50am']['mean_s']:+.2f}"),
        _macro("NumSunriseMetroDelhiFiftyMeanS", f"{sh_m['Delhi']['sr_50am']['mean_s']:+.2f}"),
        _macro("NumSunriseMetroKolkataFiftyMeanS", f"{sh_m['Kolkata']['sr_50am']['mean_s']:+.2f}"),
        _macro("NumSunriseMetroMumbaiFiftyMeanS", f"{sh_m['Mumbai']['sr_50am']['mean_s']:+.2f}"),
        _macro("NumOutlierTotalN", str(out_rep.get("n_outliers", len(out_rows)))),
        _macro("NumOutlierTithiN", str(sum(1 for r in out_rows if r["element"] == "Tithi"))),
        _macro("NumOutlierNakN", str(sum(1 for r in out_rows if r["element"] != "Tithi"))),
        _macro("NumOutlierNegN", str(sum(1 for r in out_rows if r["residual_s"] < 0))),
        _macro("NumOutlierDistAllKm", f"{round(out_rep.get('mean_moon_dist_all_km', 0.0)):,}".replace(",", "{,}")),
        _macro("NumOutlierDistKm", f"{round(out_rep.get('mean_moon_dist_outliers_km', 0.0)):,}".replace(",", "{,}")),
        _macro("NumOutlierDistDiffKm", f"{round(out_rep.get('mean_moon_dist_all_km', 0.0) - out_rep.get('mean_moon_dist_outliers_km', 0.0)):,}".replace(",", "{,}")),
        _macro("NumTithiTypoCountN", str(len(e1["tithi_label_source_typo_cases"]))),
        # E4
        _macro("NumEfourGraphN", str(e4["n_scenarios"])),
        _macro("NumEfourGraphClusters", str(e4["n_clusters"])),
        _macro("NumEfourGraphBfourAccPct", _fmt_pct(e4["b4_proposed_accuracy"], 1)),
        _macro("NumEfourGraphBfiveAccPct", _fmt_pct(e4["b5_shapley_accuracy"], 1)),
        _macro("NumEfourGraphBfourCiLo", _fmt_float(e4["b4_proposed_wilson_cluster_ci95"][0], 2)),
        _macro("NumEfourGraphBfourCiHi", _fmt_float(e4["b4_proposed_wilson_cluster_ci95"][1], 2)),
        _macro("NumEfourGraphBthreeAccPct", _fmt_pct(e4["b3_unconstrained_accuracy"], 1)),
        _macro("NumEfourGraphBthreeHybPct", _fmt_pct(e4["b3_false_historical_hybrid_rate"], 1)),
        _macro("NumEfourHoN", str(e4["heldout_n_scenarios"])),
        _macro("NumEfourHoClusters", str(e4["heldout_n_clusters"])),
        _macro("NumEfourHoBfourAccPct", _fmt_pct(e4["heldout_b4_accuracy"], 1)),
        _macro("NumEfourHoBfiveAccPct", _fmt_pct(e4["heldout_b5_accuracy"], 1)),
        _macro("NumEfourHoBfourCiLo", _fmt_float(e4["heldout_b4_wilson_cluster_ci95"][0], 2)),
        _macro("NumEfourHoBfourCiHi", _fmt_float(e4["heldout_b4_wilson_cluster_ci95"][1], 2)),
        _macro("NumEfourHoBthreeAccPct", _fmt_pct(e4["heldout_b3_accuracy"], 1)),
        _macro("NumEfourHoBthreeHybPct", _fmt_pct(e4["heldout_b3_false_hybrid_rate"], 1)),
        _macro("NumEfourHoIntMeanS", _fmt_float(e4["heldout_interaction_mean_abs_sec"], 2)),
        _macro("NumEfourRealN", str(e4["real_almanac_n_cases"])),
        _macro("NumEfourRealBfourAccPct", _fmt_pct(e4["real_almanac_b4_accuracy"], 1)),
        _macro("NumEfourRealBfiveAccPct", _fmt_pct(e4["real_almanac_b5_accuracy"], 1)),
        _macro("NumEfourHoAbstainPct", _fmt_pct(o_ho["b4"]["abstain_rate"], 1)),
        _macro("NumEfourHoBfourCovPct", _fmt_pct(o_ho["b4"]["coverage"], 1)),
        _macro("NumEfourHoBfourSelPct", _fmt_pct(o_ho["b4"]["selective_accuracy"], 1)),
        _macro("NumEfourHoBfiveSelPct", _fmt_pct(o_ho["b5"]["selective_accuracy"], 1)),
        _macro("NumEfourRealBfourCovPct", _fmt_pct(o_ra["b4"]["coverage"], 1)),
        _macro("NumEfourRealBfourSelPct", _fmt_pct(o_ra["b4"]["selective_accuracy"], 1)),
        _macro("NumEfourRealBthreeHybPct", _fmt_pct(o_ra["b3"]["invalid_hybrid_rate"], 1)),
        _macro("NumEfourAbMinProvAccPct", _fmt_pct(e4["heldout_attribution_ablations"]["minus_provenance"]["accuracy"], 1)),
        _macro("NumEfourAbMinCompatHybPct", _fmt_pct(e4["heldout_attribution_ablations"]["minus_compatibility"]["invalid_hybrid_rate"], 1)),
        _macro("NumEfourAbMinFactAccPct", _fmt_pct(e4["heldout_attribution_ablations"]["minus_multifactor"]["accuracy"], 1)),
        # E5
        _macro("NumEfiveBoundaries", str(e5["n_boundaries"])),
        _macro("NumEfiveSamples", str(e5["n_samples"])),
        _macro("NumEfiveSubminN", str(e5["strata_wilsons"]["sub_minute_0_017deg_60s"]["n"])),
        _macro("NumEfiveSubminFlipPct", _fmt_pct(e5["strata_wilsons"]["sub_minute_0_017deg_60s"]["flip_fraction"], 1)),
        _macro("NumEfiveProxSixtyInstab", _fmt_float(e5["proximal_instability_60s_mean"], 3)),
        _macro("NumEfiveGeomSixtyAccPct", _fmt_pct(e5["geometry_flip_prediction"]["dt_60s_local_rate_accuracy"], 1)),
        _macro("NumEfiveGeomOneEightyAccPct", _fmt_pct(e5["geometry_flip_prediction"]["dt_180s_local_rate_accuracy"], 1)),
        _macro("NumEfiveMcDraws", "20{,}000"),
        _macro("NumEfiveMcMaxDiffS", _fmt_float(max(mc_diffs), 3)),
        _macro("NumEfiveDelhiJunOneArcminUc", _fmt_float(delhi_jun_10["half_width_seconds"], 3)),
        _macro("NumEfiveDelhiJunHalfArcminUc", _fmt_float(delhi_jun_05["half_width_seconds"], 3)),
        _macro("NumEfiveChennaiJunOneArcminUc", _fmt_float(chen_jun_10["half_width_seconds"], 3)),
        _macro("NumEfiveCentralJunOneArcminUc", _fmt_float(cent_jun_10["half_width_seconds"], 3)),
        _macro("NumEfiveDelhiJunMcS", _fmt_float(delhi_jun_10["mc_sigma_seconds"], 3)),
        _macro("NumEfiveStressGumS", _fmt_float(stress["half_width_seconds"], 2)),
        _macro("NumEfiveStressMcS", _fmt_float(stress["mc_sigma_seconds"], 2)),
        _macro("NumEfiveStressQlowS", _fmt_float(stress["mc_q025_seconds"], 1)),
        _macro("NumEfiveStressQhighS", _fmt_float(stress["mc_q975_seconds"], 1)),
        _macro("NumEfiveStressSigmaDiffPct", _fmt_pct(stress_diff_pct, 1)),
        _macro("NumEfiveSauraVarS", _fmt_float(abs(saura_var["nominal_value"]), 2)),
        _macro("NumEfiveArdVarS", _fmt_float(abs(ard_var["nominal_value"]), 2)),
        _macro("NumEfiveSunriseScenS", _fmt_float(abs(sunrise_var["nominal_value"]), 2)),
        # E6 & E7
        _macro("NumEsixYamlLines", str(e6["declarative_yaml_lines"])),
        _macro("NumEsixCovRatio", _fmt_float(e6["evidence_coverage_ratio"], 3)),
        _macro("NumStrictCovRatio", _fmt_float(float(strict_row["evidence_coverage_ratio"]), 3)),
        _macro("NumGenCovRatio", _fmt_float(float(gen_row["evidence_coverage_ratio"]), 3)),
        _macro("NumGenPrimDocPct", _fmt_pct(float(gen_row["primary_documented_fraction"]), 1)),
        _macro("NumEsevenSubprocesses", str(e7["n_subprocesses"])),
        _macro("NumEsevenSidMs", _fmt_float(b7["siddhanta_exact"]["median_day_ms"], 2)),
        _macro("NumEsevenSidRps", _fmt_float(b7["siddhanta_exact"]["events_per_sec"], 2)),
        _macro("NumEsevenSidRssMb", _fmt_float(b7["siddhanta_exact"]["peak_memory_mb"], 1)),
        _macro("NumEsevenDeMs", _fmt_float(b7["skyfield_de440s"]["median_day_ms"], 2)),
        _macro("NumEsevenDeRps", _fmt_float(b7["skyfield_de440s"]["events_per_sec"], 2)),
        _macro("NumEsevenDeRssMb", _fmt_float(b7["skyfield_de440s"]["peak_memory_mb"], 1)),
        _macro("NumEsevenAeMs", _fmt_float(b7["astronomy_engine_vsop"]["median_day_ms"], 2)),
        _macro("NumEsevenAeRps", _fmt_float(b7["astronomy_engine_vsop"]["events_per_sec"], 2)),
        _macro("NumEsevenAeRssMb", _fmt_float(b7["astronomy_engine_vsop"]["peak_memory_mb"], 1)),
        _macro("NumEsevenSidWinStrictShort", str(cos["siddhanta_exact"]["win_strict_sha256_prefix"])),
        _macro("NumEsevenSidLinStrictShort", str(cos["siddhanta_exact"]["linux_strict_sha256_prefix"])),
        _macro("NumEsevenSidQuantShort", str(cos["siddhanta_exact"]["win_quantized_sha256_prefix"])),
        _macro("NumEsevenDeWinStrictShort", str(cos["skyfield_de440s"]["win_strict_sha256_prefix"])),
        _macro("NumEsevenDeLinStrictShort", str(cos["skyfield_de440s"]["linux_strict_sha256_prefix"])),
        _macro("NumEsevenDeQuantShort", str(cos["skyfield_de440s"]["win_quantized_sha256_prefix"])),
        _macro("NumEsevenAeWinStrictShort", str(cos["astronomy_engine_vsop"]["win_strict_sha256_prefix"])),
        _macro("NumEsevenAeLinStrictShort", str(cos["astronomy_engine_vsop"]["linux_strict_sha256_prefix"])),
        _macro("NumEsevenAeQuantShort", str(cos["astronomy_engine_vsop"]["win_quantized_sha256_prefix"])),
        _macro("NumEsevenLinSidMs", _fmt_float(cos["siddhanta_exact"]["linux_median_day_ms"], 2)),
        _macro("NumEsevenLinDeMs", _fmt_float(cos["skyfield_de440s"]["linux_median_day_ms"], 2)),
        _macro("NumEsevenLinAeMs", _fmt_float(cos["astronomy_engine_vsop"]["linux_median_day_ms"], 2)),
        _macro("NumEsevenLinSidRssMb", _fmt_float(cos["siddhanta_exact"]["linux_peak_rss_mb"], 1)),
        _macro("NumEsevenLinDeRssMb", _fmt_float(cos["skyfield_de440s"]["linux_peak_rss_mb"], 1)),
        _macro("NumEsevenLinAeRssMb", _fmt_float(cos["astronomy_engine_vsop"]["linux_peak_rss_mb"], 1)),
    ]
    (GEN_DIR / "numbers.tex").write_text("\n".join(macros) + "\n", encoding="utf-8")

    # Supplementary Table I-A: RQ <-> Validation Criteria alignment
    t_rq = r"""\begin{table*}[t]
\centering
\caption{Research Questions (RQ1--RQ6) Aligned to Validation Criteria, Evaluation Metrics, and Paper Sections.}
\label{tab:rq_matrix}
\scriptsize
\resizebox{\textwidth}{!}{
\begin{tabular}{llllll}
\toprule
RQ & Theme & Criterion & Benchmark Partition & Quantitative Criterion & Location \\
\midrule
RQ1 & Source-grounded specification & VC1 & 12 YAML profiles & Partition sum $=N$; gate rejects gaps & Sec.~III-D, Tab.~\ref{tab:profile_completeness} \\
RQ2 & Verification without false positives & VC2 & E1--E3 + 294 AST & Aligned disagree $=0\%$; Hyb $F_1>\text{Ex}$, $\text{FPR}=0$ & Sec.~VI-A--C, Tab.~\ref{tab:e3_fault} \\
RQ3 & Graph \& bundle attribution & VC3 & E4 (Graph+HO+Reg.) & Zero invalid hybrids; Shapley eff.\ $=0$ & Sec.~III-E, Sec.~VI-D, Tab.~\ref{tab:e4_attr} \\
RQ4 & Separated uncertainty & VC4 & E5 (96 cusp + GUM/MC) & Geom.\ flip acc.\ $\ge 90\%$; 5 non-conflated classes & Sec.~III-F, Sec.~VI-E, Tab.~\ref{tab:e5_uncertainty} \\
RQ5 & Deterministic repeatability & VC5 & E7 (Win + WSL2) & $1$ distinct strict/host; identical quantized SHA-256 & Sec.~VI-F, Tab.~\ref{tab:e7_perf} \\
RQ6 & Declarative extensibility & VC6 & E6 (3rd school YAML) & $0$ core Python changes; 5 suites reused & Sec.~VI-F, Tab.~\ref{tab:e6_ext} \\
\bottomrule
\end{tabular}
}
\end{table*}
"""
    (GEN_DIR / "table_ia_rqs.tex").write_text(t_rq, encoding="utf-8")

    # Supplementary E1 4-way Timestamp Hypothesis Table
    ts_rows = []
    for row in e1["timestamp_hypothesis_test"]:
        ts_rows.append(
            f"{row['hypothesis']} & {row['n_epochs']} & {row['sun_mae_arcsec']:.3f}'' & {row['sun_max_arcsec']:.3f}'' & "
            f"{row['moon_mae_arcsec']:.3f}'' & {row['moon_bias_arcsec']:+.3f}'' & {row['moon_max_arcsec']:.3f}'' \\\\"
        )
    t_ts = (
        "\\begin{table}[t]\n\\centering\n"
        "\\caption{Four-Way Time-Scale Hypothesis Test Against 365 Daily IMD 1'' Nirayana Longitudes (Printed \\texttt{5h-29m I.S.T.}).}\n"
        "\\label{tab:timestamp_test}\n\\scriptsize\n\\resizebox{\\columnwidth}{!}{\n\\begin{tabular}{lrrrrrr}\n\\toprule\n"
        "Hypothesis & $N$ & Sun MAE & Sun Max & Moon MAE & Moon Bias & Moon Max \\\\\n\\midrule\n"
        + "\n".join(ts_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n\\end{table}\n"
    )
    (GEN_DIR / "table_e1_timestamps.tex").write_text(t_ts, encoding="utf-8")

    # Supplementary E1 Solar Transit Baseline Table
    ing_rows = []
    for m in ing:
        lbl_tex = (
            m["label"]
            .replace("°", "\\textdegree{}")
            .replace("Δ", "$\\Delta$")
            .replace("ψ", "$\\psi$")
        )
        ing_rows.append(
            f"{lbl_tex} & {m['mae_s']:.2f} s & {m['bias_s']:+.2f} s & {m['sd_s']:.2f} s & "
            f"{m['max_abs_s']:.2f} s & ${m['implied_ayanamsa_offset_arcsec']:+.2f} \\pm {m['implied_ayanamsa_se_arcsec']:.2f}''$ \\\\"
        )
    t_ing = (
        "\\begin{table*}[t]\n\\centering\n"
        "\\caption{Benchmark Comparison Across All 13 IMD Saka 1948 Solar R\\={a}\\'{s}i Transits Under Candidate Ayan\\={a}\\d{m}\\'{s}a Models.}\n"
        "\\label{tab:ingress_baselines}\n\\scriptsize\n\\resizebox{\\textwidth}{!}{\n\\begin{tabular}{lrrrrr}\n\\toprule\n"
        "Ayan\\={a}\\d{m}\\'{s}a Model & MAE & Mean Bias & SD & Max Abs & Implied Offset $\\Delta A \\pm \\text{SE}$ \\\\\n\\midrule\n"
        + "\n".join(ing_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n\\end{table*}\n"
    )
    (GEN_DIR / "table_e1_ingresses.tex").write_text(t_ing, encoding="utf-8")

    # Supplementary E2 Horizons EOP Three-Subset Table
    h_rows = []
    for key, lbl in (
        ("measured", "Measured EOP ($\\le$ 2026-12-02)"),
        ("predicted", "Predicted EOP (2026-12-03..2027-02-27)"),
        ("held_out_beyond_eop", "Beyond EOP Horizon ($>$ 2027-02-27)"),
    ):
        s = hsub[key]
        h_rows.append(
            f"{lbl} & {s['n_epochs']} & {s['de440s_sun_arcsec']['mae']:.3f}'' ({s['de440s_sun_arcsec']['max']:.3f}'') & "
            f"{s['de440s_moon_arcsec']['mae']:.3f}'' ({s['de440s_moon_arcsec']['max']:.3f}'') & "
            f"{s['ae_sun_arcsec']['mae']:.3f}'' ({s['ae_sun_arcsec']['max']:.3f}'') & "
            f"{s['ae_moon_arcsec']['mae']:.3f}'' ({s['ae_moon_arcsec']['max']:.3f}'') \\\\"
        )
    t_hsub = (
        "\\begin{table*}[t]\n\\centering\n"
        "\\caption{JPL Horizons DE441 Validation Stratified by {\\normalfont\\ttfamily eop.261202.p270228} EOP Coverage Regime.}\n"
        "\\label{tab:horizons_subsets}\n\\scriptsize\n\\resizebox{\\textwidth}{!}{\n\\begin{tabular}{lrrrrr}\n\\toprule\n"
        "Horizons EOP Subset & $N$ & DE440s Sun MAE (Max) & DE440s Moon MAE (Max) & AE Sun MAE (Max) & AE Moon MAE (Max) \\\\\n\\midrule\n"
        + "\n".join(h_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n\\end{table*}\n"
    )
    (GEN_DIR / "table_e2_horizons_subsets.tex").write_text(t_hsub, encoding="utf-8")

    # Supplementary E1 Sunrise Diagnostic Hypotheses Table (incl. +5.5h IST-as-UT scan & NLL jitter)
    sr_hyps = [
        ("baseline_fixed_47am", "Baseline DE440s ($47'$ fixed depression)"),
        ("variable_solar_semidiameter", "Variable solar semidiameter ($31.1'$--$32.2'$)"),
        ("refraction_30am_plus_16am", "Lower refraction ($30'+16'=46'$)"),
        ("refraction_34am_plus_16am", "Standard $34'+16'=50'$ limb depression"),
        ("geocentric_latitude", "Geocentric vs.\\ geodetic latitude ($-0.156^\\circ$)"),
        ("elevation_300m_dip", "Observer elevation $300\\,\\text{m}$ horizon dip"),
        ("closed_form_noon_12h_ist", "Simplified closed-form noon ($12\\text{h}$ IST)"),
        ("dh_plus_5_5h_ist_as_ut_sr", "Solar ephemeris at $+5.5\\text{h}$ IST-as-UT (SR)"),
        ("dh_plus_5_5h_ist_as_ut_ss", "Solar ephemeris at $+5.5\\text{h}$ IST-as-UT (SS)"),
    ]
    sr_rows = []
    for k, lbl in sr_hyps:
        v = sh_c[k]
        jit = v.get("jitter_sd_s", 0.0)
        sr_rows.append(
            f"{lbl} & {v['mean_s']:+.2f} s & {v['sd_s']:.2f} s & {jit:.2f} s & {v['max_s']:.2f} s & {v['n_exceed_30s']} \\\\"
        )
    t_sr = (
        "\\begin{table}[t]\n\\centering\n"
        "\\caption{Central-Location IMD Sunrise/Sunset Residual Sensitivity Across Candidate Astronomical and Time-Scale Hypotheses ($N=365$; Pre-Rounding Jitter $\\sigma_j$).}\n"
        "\\label{tab:e1_sunrise_diag}\n\\scriptsize\n\\resizebox{\\columnwidth}{!}{\n\\begin{tabular}{lrrrrr}\n\\toprule\n"
        "Model Hypothesis & Mean & SD & $\\sigma_j$ & Max & $>30$ s \\\\\n\\midrule\n"
        + "\n".join(sr_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n\\end{table}\n"
    )
    (GEN_DIR / "table_e1_sunrise_diag.tex").write_text(t_sr, encoding="utf-8")

    # Supplementary E1 Lunar Boundary Outliers, Full-Sample Perigee & NLL Timing Audit Table
    tithi_out = [r for r in out_rows if r["element"] == "Tithi"]
    nak_out = [r for r in out_rows if r["element"] != "Tithi"]
    nak_dates_str = ", ".join(str(d) for d in out_rep.get("nakshatra_outlier_dates_14", []))
    typo_str = "; ".join(
        f"\\texttt{{{c['gregorian_date']}}}: \\texttt{{{c['raw_html_text']}}}"
        for c in e1["tithi_label_source_typo_cases"]
    )
    tithi_psp = psp.get("tithi", {})
    nak_psp = psp.get("nakshatra", {})
    comb_psp = psp.get("combined", {})
    t_nll = nll.get("tithi", {})
    n_nll = nll.get("nakshatra", {})
    out_summary_rows = [
        f"Tithi ($n={tithi_psp.get('n', 354)}$) & {len(tithi_out)} ({sum(1 for r in tithi_out if r['residual_s'] < 0)} neg.) & "
        f"{t_nll.get('shift_s', 0.0):+.2f} s / {t_nll.get('jitter_sd_s', 0.0):.2f} s & "
        f"$p={tithi_psp.get('spearman_dist_vs_abs_p', 1.0):.3f}$ \\\\",
        f"Nak\\d{{s}}atra ($n={nak_psp.get('n', 350)}$) & {len(nak_out)} ({sum(1 for r in nak_out if r['residual_s'] < 0)} neg.) & "
        f"{n_nll.get('shift_s', 0.0):+.2f} s / {n_nll.get('jitter_sd_s', 0.0):.2f} s & "
        f"$p={nak_psp.get('spearman_dist_vs_abs_p', 1.0):.3f}$ \\\\",
        f"Combined lunar ($n={comb_psp.get('n', 704)}$) & {len(out_rows)} ({sum(1 for r in out_rows if r['residual_s'] < 0)} neg.) & "
        f"$b<0$ explains neg.\\ skew & "
        f"$r={comb_psp.get('spearman_dist_vs_abs_r', 0.0):+.4f},\\ p={comb_psp.get('spearman_dist_vs_abs_p', 1.0):.3f}$ \\\\",
    ]
    t_out = (
        "\\begin{table}[t]\n\\centering\n"
        "\\caption{Uniform+$\\mathcal{N}(b,\\sigma_j^2)$ Quantization NLL Audit, Full-Sample Earth--Moon Distance Spearman Tests, and All 14 Nak\\d{s}atra Outliers ($|\\Delta t|>30$ s).}\n"
        "\\label{tab:e1_outliers}\n\\scriptsize\n\\resizebox{\\columnwidth}{!}{\n\\begin{tabular}{lrrr}\n\\toprule\n"
        "Cohort & $>30$ s Count & NLL Shift $b$ / $\\sigma_j$ & Spearman $|\\Delta t|$ vs.\\ $d_{\\text{Moon}}$ \\\\\n\\midrule\n"
        + "\n".join(out_summary_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n"
        + f"\\\\[2pt]\\raggedright\\scriptsize\\textbf{{All 14 Nak\\d{{s}}atra $>30$ s dates:}} {nak_dates_str}. "
        + f"\\textbf{{HTML string omissions:}} {typo_str}.\n"
        + "\\end{table}\n"
    )
    (GEN_DIR / "table_e1_outliers.tex").write_text(t_out, encoding="utf-8")

    # Supplementary Out-of-Sample Saka 1947 + External Panchanga Baselines Table
    ext_rows = [
        f"Beyond Panchanga (DE440s Eq.~(5)) & $0.00''$ & {dl_de_sun['mae_arcsec']:.2f}'' & {dl_de_moon['mae_arcsec']:.2f}'' & {rr['tithi']['mae_s']:.2f} s & {rr['nakshatra']['mae_s']:.2f} s & {rr['yoga']['mae_s']:.2f} s ({rr['yoga']['n_exceed_30s']}) \\\\",
        f"SwissEph (\\texttt{{SE\\_SIDM\\_LAHIRI}}) & ${sw_lah.get('longitudes_0h_tt', {}).get('ayanamsa_minus_imd_eq5_mean_arcsec', 0.0):+.2f}''$ & {sw_lah.get('longitudes_0h_tt', {}).get('sun_1arcsec_mae_arcsec', 0.0):.2f}'' & {sw_lah.get('longitudes_0h_tt', {}).get('moon_1arcsec_mae_arcsec', 0.0):.2f}'' & {sw_lah.get('tithi_events', {}).get('mae_s', 0.0):.2f} s & {sw_lah.get('nakshatra_events', {}).get('mae_s', 0.0):.2f} s & {sw_lah.get('yoga_events', {}).get('mae_s', 0.0):.2f} s ({sw_lah.get('yoga_events', {}).get('n_exceed_30s', 0)}) \\\\",
        f"SwissEph (\\texttt{{SE\\_SIDM\\_TRUE\\_CITRA}}) & ${sw_tc.get('longitudes_0h_tt', {}).get('ayanamsa_minus_imd_eq5_mean_arcsec', 0.0):+.2f}''$ & {sw_tc.get('longitudes_0h_tt', {}).get('sun_1arcsec_mae_arcsec', 0.0):.2f}'' & {sw_tc.get('longitudes_0h_tt', {}).get('moon_1arcsec_mae_arcsec', 0.0):.2f}'' & --- & --- & --- \\\\",
        f"Astronomy Engine (Aligned VSOP/ILE54) & $0.00''$ & {e1['vsop_0h_tt_sun_mae_arcsec']:.2f}'' & {e1['vsop_0h_tt_moon_mae_arcsec']:.2f}'' & {ae_ext.get('tithi_events', {}).get('mae_s', 0.0):.2f} s & {ae_ext.get('nakshatra_events', {}).get('mae_s', 0.0):.2f} s & {ae_ext.get('yoga_events', {}).get('mae_s', 0.0):.2f} s ({ae_ext.get('yoga_events', {}).get('n_exceed_30s', 0)}) \\\\",
    ]
    t_ext = (
        "\\begin{table*}[t]\n\\centering\n"
        "\\caption{Comparison Against External Panchanga Backends Over Saka 1948 ({\\normalfont\\ttfamily pyswisseph} 2.10 as Proxy for {\\normalfont\\itshape VedicDateTime}/{\\normalfont\\ttfamily drik-panchanga}/{\\normalfont\\ttfamily jyotisha}; {\\normalfont\\ttfamily astronomy-engine} for {\\normalfont\\ttfamily surendrajat/panchang}).}\n"
        "\\label{tab:external_baselines}\n\\scriptsize\n\\resizebox{\\textwidth}{!}{\n\\begin{tabular}{lrrrrrr}\n\\toprule\n"
        "Backend / Baseline & $\\Delta A$ vs.\\ Eq.~(5) & Sun $1''$ MAE & Moon $1''$ MAE & Tithi MAE & Nak\\d{s}atra MAE & Yoga MAE ($>30$ s) \\\\\n\\midrule\n"
        + "\n".join(ext_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n\\end{table*}\n"
    )
    (GEN_DIR / "table_external_baselines.tex").write_text(t_ext, encoding="utf-8")

    # Supplementary Out-of-Sample Saka 1947 (0.0001" nirlon + 5-city SMRS 50') Table
    oos_rows = [
        f"Nirlon 0.0001'' Moon (Saka 1947 pre-anchor) & {oos47_m.get('n', 0)} & {oos47_m.get('mean_arcsec', 0.0):+.4f}'' & {oos47_m.get('sd_arcsec', 0.0):.4f}'' & {oos47_m.get('mae_arcsec', 0.0):.4f}'' \\\\",
        f"Nirlon 0.0001'' Sun (Saka 1947 pre-anchor) & {oos47_s.get('n', 0)} & {oos47_s.get('mean_arcsec', 0.0):+.4f}'' & {oos47_s.get('sd_arcsec', 0.0):.4f}'' & {oos47_s.get('mae_arcsec', 0.0):.4f}'' \\\\",
        f"Nirlon 0.0001'' Moon (Saka 1948 in-sample) & {oos48_m.get('n', 0)} & {oos48_m.get('mean_arcsec', 0.0):+.4f}'' & {oos48_m.get('sd_arcsec', 0.0):.4f}'' & {oos48_m.get('mae_arcsec', 0.0):.4f}'' \\\\",
        f"Nirlon 0.0001'' Sun (Saka 1948 in-sample) & {oos48_s.get('n', 0)} & {oos48_s.get('mean_arcsec', 0.0):+.4f}'' & {oos48_s.get('sd_arcsec', 0.0):.4f}'' & {oos48_s.get('mae_arcsec', 0.0):.4f}'' \\\\",
    ]
    for cname in ("Chennai", "Delhi", "Kolkata", "Mumbai", "Ujjain"):
        cs = smrs_oos.get(cname, {})
        if cs:
            oos_rows.append(
                f"SMRS 50' Sunrise ({cname}, Saka 1947 / 1948) & 97 / 285 & {cs['saka1947_n97_mean_s']:+.2f} / {cs['saka1948_n285_mean_s']:+.2f} s & {cs['saka1947_n97_sd_s']:.2f} / {cs['saka1948_n285_sd_s']:.2f} s & --- \\\\"
            )
    t_oos = (
        "\\begin{table}[t]\n\\centering\n"
        "\\caption{Pre-Anchor Out-of-Sample Validation Against Official 0.0001'' IMD Longitudes and 5-City SMRS 50' Sunrise PDFs (Zero Refitting).}\n"
        "\\label{tab:e1_oos}\n\\scriptsize\n\\resizebox{\\columnwidth}{!}{\n\\begin{tabular}{lrrrr}\n\\toprule\n"
        "Out-of-Sample Target & $N$ & Mean Bias & SD & MAE \\\\\n\\midrule\n"
        + "\n".join(oos_rows)
        + "\n\\bottomrule\n\\end{tabular}\n}\n\\end{table}\n"
    )
    (GEN_DIR / "table_e1_oos_1947.tex").write_text(t_oos, encoding="utf-8")

    return {
        "numbers": str(GEN_DIR / "numbers.tex"),
        "tables": [
            "table_ia_rqs.tex",
            "table_e1_timestamps.tex",
            "table_e1_ingresses.tex",
            "table_e2_horizons_subsets.tex",
            "table_e1_sunrise_diag.tex",
            "table_e1_outliers.tex",
            "table_external_baselines.tex",
            "table_e1_oos_1947.tex",
        ],
    }


if __name__ == "__main__":
    out = build_all()
    print("Generated Paper-as-Code artifacts:", out)
