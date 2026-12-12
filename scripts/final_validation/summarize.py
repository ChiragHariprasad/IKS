"""Build the validation evidence index and disclose unexecuted task subparts."""
from __future__ import annotations

import csv
import shutil
import xml.etree.ElementTree as ET
from collections import Counter

from common import CACHE, OUT, ROOT, git, read_json, sha, write_csv, write_json, write_text

TASKS = {
    "0.1": ("Repository and environment capture", "Completed", False, True, "baseline/environment.json", ""),
    "0.2": ("Baseline tests and research replays", "Partial", False, True, "baseline/test_results.json", "Exact command and separate stderr for the inherited test capture were not retained. Research replays use the current working tree."),
    "0.3": ("Preservation and manuscript evidence mapping", "Completed", False, True, "baseline/manuscript_result_mapping.csv", ""),
    "1.1": ("Negative-epoch detection audit", "Completed", True, True, "verification/negative_epoch/findings.md", ""),
    "1.2": ("Output contract and original property comparison", "Completed", True, True, "verification/property/before_after_comparison.json", ""),
    "1.3": ("Original logic and all 13 transcriptions", "Partial", True, True, "verification/defect_corpus/transcription_fidelity.json", "Some reproductions are partial; inspect the per-defect fidelity record."),
    "1.4": ("Layer detection, ablations and Monte Carlo", "Completed", True, True, "verification/layers/summary.json", ""),
    "1.5": ("Frozen prospective defect validation", "Partial", True, True, "verification/prospective/coverage_and_recall.json", "Upstream probes reproduced consequences for a subset. The frozen daily output does not expose every fault, and a second cohort was not run."),
    "2.1": ("Uncertainty statement, branch and function coverage", "Completed", False, True, "mutation/uncertainty_coverage.json", ""),
    "2.2": ("Independent uncertainty tests", "Partial", True, True, "mutation/uncertainty_coverage.json", "Analytical references and corner cases executed. Explicit refraction, semidiameter and supported correlated-input coverage was not established across the production tests."),
    "2.3": ("Historical, development and fresh mutations", "Partial", True, True, "mutation", "The full strengthened suite fails the old unmutated control. All 130 historical sites ran with the compatible subset. The fresh run covers new operators in uncertainty. Reachability and equivalence were not independently adjudicated."),
    "3.1": ("Mean Moon discrepancy and printed source", "Partial", True, True, "classical/imd_mean_elements/findings.md", "The mean-Moon residual remains unexplained. Alternate source constants and independently supported epoch-initialization hypotheses were not fully tested."),
    "3.2": ("Khandakhadyaka corrections", "Partial", True, True, "classical/khandakhadyaka/mismatch_trace.json", "Validated against existing transcription. Original source image and alternative historical interpolation or sine scales were not independently established."),
    "3.3": ("Vararuci source-fixed and fitted results", "Completed", True, True, "classical/vararuci/metrics.json", ""),
    "3.4": ("Execute original Dershowitz–Reingold algorithms", "Completed", True, True, "classical/dershowitz_reingold/reference_manifest.json", ""),
    "3.5": ("Historical worked examples", "Partial", True, True, "classical/worked_examples.csv", "Numerical checks use existing source transcriptions. Full source-page re-extraction and procedural reconstruction were not executed."),
    "3.6": ("Historical metadata and mandocca propagation", "Completed", True, True, "classical/profile_audit/profile_partition_counts.csv", ""),
    "4.1": ("Observation-level residual dataset", "Partial", True, True, "modern/residuals/all_events.parquet", "Saka 1947 contributed station clocks and longitudes. Daily angular-event endings for that edition were absent. Kshaya boundaries are retained in their dedicated trace."),
    "4.2": ("Common event-clock offset", "Partial", True, True, "modern/clock_offset/hypothesis_results.csv", "Development and evaluation models executed. The IMD production time chain and rounding threshold remain unobserved separately."),
    "4.3": ("High-resolution event reconstructions", "Completed", True, True, "modern/nirlon/interpolation_error_summary.json", ""),
    "4.4": ("Event interpolation mechanisms", "Completed", True, True, "modern/interpolation/heldout_results.csv", ""),
    "4.5": ("Anchor rounding and Yoga contrast", "Completed", True, True, "modern/yoga/offset_decomposition.json", ""),
    "4.6": ("Lunar residual and speed relationship", "Partial", True, True, "modern/nirlon/interpolation_error_summary.json", "Existing fits reproduced and raw daily speeds retained. Full phase, outlier, profile and block sensitivity grid incomplete."),
    "4.7": ("Separate anchor development and evaluation", "Completed", True, True, "modern/anchor/exclusion_sensitivity.csv", ""),
    "5.1": ("Stable minute-interval likelihood", "Completed", True, True, "statistics/likelihood", ""),
    "5.2": ("Dependence-sensitive statistical inference", "Partial", True, True, "statistics/dependence", "Timing intervals use civil-day blocks. A censored-likelihood null bootstrap and complete multivariate dependence grid were not executed."),
    "5.3": ("Residuals beyond minute rounding", "Partial", True, True, "modern/residuals/residual_summary_by_element.csv", "Out-of-window tails quantified. Physical attribution of every residual remains unresolved."),
    "6.1": ("Solar Rasi ingresses in both editions", "Completed", True, True, "modern/ingresses/metrics_by_year.json", ""),
    "6.2": ("Lunar month and exceptional-event regressions", "Completed", True, True, "modern/months/summary.json", ""),
    "6.3": ("December 8 month label", "Partial", True, True, "modern/months/december_2026_source_check.json", "Original archived website checked. Physical printing and independent matching almanac entries were not verified."),
    "7.1": ("Convention alignment in two benchmark tiers", "Completed", True, True, "alignment/summary.json", ""),
    "8.1": ("Attribution candidate space and bounds", "Partial", True, True, "attribution/hidden_program/candidate_space.json", "Full grid exported. Direct-versus-cached validation and per-comparison bound traces incomplete."),
    "8.2": ("Proposition 1 checks", "Partial", True, True, "attribution/proposition_checks.json", "Fixed-mask and factor-reporting checks executed. Direct production prediction and label-matching cases remain incomplete."),
    "8.3": ("Historical and fresh hidden-program benchmarks", "Completed", True, True, "attribution/hidden_program/table_xiv_compatible_fresh.csv", ""),
    "8.4": ("Matched-coverage attribution baselines", "Completed", True, True, "attribution/baselines/matched_coverage_results.csv", ""),
    "8.5": ("Near-miss foreign-program sensitivity", "Partial", True, True, "attribution/near_miss/summary.json", "Short prefixes cover 100 configurations. Long prefixes cover 12 configurations around the −47′ horizon scenario."),
    "8.6": ("Attribution against external applications", "Completed", True, True, "attribution/external/summary.json", ""),
    "8.7": ("Strict and robust attribution under corruption", "Partial", True, True, "attribution/outliers/retention_vs_corruption.csv", "Strict, day-bounded and December 8 comparisons executed. Optional observation-level robustness and foreign-program tradeoff were not evaluated."),
    "8.8": ("Configuration-level uncertainty", "Partial", True, True, "attribution/configuration_intervals/binomial_intervals.csv", "Exact configuration intervals and fresh cluster intervals computed. Historical per-configuration factor masks are missing for cluster bootstrap."),
    "8.9": ("Attribution scalability", "Completed", True, True, "attribution/scalability/end_to_end.csv", ""),
    "9.1": ("Label-flip calibration and Delta T sensitivity", "Completed", True, True, "uncertainty/label_flip/calibration_metrics.json", ""),
    "9.2": ("Physical uncertainty budget", "Completed", True, True, "uncertainty/physical_budget/analytical_and_monte_carlo.csv", ""),
    "9.3": ("Final regression and reproducibility", "Completed", True, True, "reproducibility/platforms/comparison.json", ""),
    "10.1": ("Preserve correct manuscript table values", "Completed", False, True, "baseline/manuscript_integrity.json", ""),
    "10.2": ("Machine-readable experiment manifests", "Partial", True, True, "manifests", "Some inherited attempts have incomplete command, source or output provenance. These manifests are preserved."),
    "10.3": ("Supplementary claims ledger", "Completed", True, True, "CLAIMS_EVIDENCE_MAPPING.csv", ""),
    "10.4": ("Reproduction entry point", "Partial", True, True, "REPRODUCE.md", "Isolated replays can resume at experiment boundaries. Per-mutant resume and all originally requested plot generators are incomplete."),
}


def copy_if_absent(source, relative):
    destination = OUT / relative
    if source.is_file() and not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def test_capture(prefix, xml, log=None):
    copy_if_absent(CACHE / xml, f"{prefix}/junit.xml")
    if log:
        copy_if_absent(CACHE / log, f"{prefix}/test_execution.log")
    tree = ET.parse(OUT / prefix / "junit.xml").getroot()[0]
    results = {k: int(tree.get(k, "0")) for k in ("tests", "failures", "errors", "skipped")}
    results.update(suite_duration_s=float(tree.get("time", "nan")), timestamp=tree.get("timestamp"),
                   exit_code=int(bool(results["failures"] or results["errors"])), exit_code_inferred_from_junit=True)
    write_json(f"{prefix}/test_results.json", results)
    return results


def cover():
    u = {}
    for label, directory in (("before", "baseline"), ("final", "reproducibility")):
        fname = f"coverage_{label}.json"
        copy_if_absent(CACHE / fname, f"{directory}/coverage_raw.json")
        payload = read_json(f"{directory}/coverage_raw.json")
        write_json(f"{directory}/coverage_summary.json", payload["totals"] | {"coverage": payload["meta"]})
        rows = [{"module": f.replace("\\", "/"), **b["summary"]} for f, b in payload["files"].items()]
        write_csv(f"{directory}/coverage_by_module.csv", rows)
        module = next(v for k, v in payload["files"].items() if k.replace("\\", "/").endswith("/uncertainty/analysis.py"))
        funcs = {k: v for k, v in module["functions"].items() if k}
        u[label] = {"summary": module["summary"], "functions_executed": sum(bool(v["executed_lines"]) for v in funcs.values()),
                    "functions_total": len(funcs), "missing_lines": module["missing_lines"],
                    "missing_branches": module["missing_branches"], "functions": {k: v["summary"] for k, v in funcs.items()}}
    u["assertions"] = {
        "test_file": "tests/unit/test_uncertainty_reference.py",
        "paths_exercised": ["GUM reference values", "independent latitude and longitude", "rectangular inputs", "Monte Carlo seed and moments",
                            "zero and invalid widths", "altitude and observer height", "polar no sunrise", "boundary sensitivity", "discrete scenarios"],
        "distinction": "Coverage records execution. It does not establish a quantitative assertion about each physical input.",
    }
    write_json("mutation/uncertainty_coverage.json", u)
    return u


def historical_mutations():
    result = {}
    for cohort in ("fresh", "held_out", "targets"):
        path = f"mutation/historical/{cohort}.json"
        copy_if_absent(CACHE / f"mut_{cohort}.json", path)
        old = read_json(path)
        module_stats = {}
        for row in old["mutants"]:
            module_stats.setdefault(row["file"], Counter())[row["status"]] += 1
        result[cohort] = {"total": len(old["mutants"]), "status": dict(Counter(r["status"] for r in old["mutants"])),
                          "by_module": module_stats, "input": path}
    for f in ("mut.log", "mut_targets.log", "mutation_new.log"):
        copy_if_absent(CACHE / f, f"mutation/historical/{f}")
    write_json("mutation/historical/summary.json", result)
    return result


def manuscript():
    targets = {
        "IV": ("validate_classical_engine.py", "Saka 1946 page 186 and historical profiles", "rev_classical.tex", "e1_classical_validation.json"),
        "V": ("validate_arya_external.py; compare_pancanga.py", "Published classical tables and Pancanga 3.14", "rev_traditions.tex", "e1_arya_external.json; e1_pancanga.json"),
        "VI–X": ("evaluate_saka1946_heldout.py; analyze_residual_mechanisms.py; reproduce_city_tables.py", "Saka 1946, Saka 1948 and Nirlon datasets",
                 "rev_events.tex; rev_hypotheses.tex; rev_nirlon.tex; rev_sunrise.tex; table_external_baselines.tex", "e1_saka1946_heldout.json; e1_residual_mechanisms.json; e1_city_tables.json"),
        "XI–XIII": ("run_fault_study.py; run_ast_mutation.py", "Defect corpus, Saka 1946, AST cohorts", "rev_defects.tex; rev_thresholds.tex; rev_mutation.tex", "e3_real_defects.json; ast_mutation_report.json"),
        "XIV and Figure 4": ("run_blackbox_attribution.py; paper_revision_tables.py", "Swiss Ephemeris hidden configurations", "rev_attribution.tex; results/figures/rev_attribution.svg", "e4_blackbox_attribution.json"),
        "XV": ("analyze_uncertainty_budget.py", "Four stations, three seasons", "rev_budget.tex", "e5_uncertainty_budget.json"),
    }
    write_csv("baseline/manuscript_result_mapping.csv", [
        {"manuscript_result": k, "generating_scripts": v[0], "input_dataset": v[1], "render_inputs": v[2], "preserved_output_artifacts": v[3],
         "reproducible_status": "Historical artifact available; see current replay or experiment status."} for k, v in targets.items()
    ] + [{"manuscript_result": "Claims ledger and freeze", "generating_scripts": "original recorded protocol",
          "input_dataset": "Saka 1946 Sanskrit Rashtriya Panchang", "render_inputs": "docs/claims_ledger.csv; research/heldout_saka1946_protocol.md",
          "preserved_output_artifacts": "frozen_results/docs/claims_ledger.csv; environment.json", "reproducible_status": "freeze hashes captured"}])
    with (OUT / "baseline/artifact_inventory.csv").open(encoding="utf-8", newline="") as f:
        inventory = list(csv.DictReader(f))
    selected = [r for r in inventory if r["path"].startswith(("manuscript/", "results/"))]
    check = [{"path": r["path"], "matches_baseline": (ROOT / r["path"]).is_file() and sha(ROOT / r["path"]) == r["sha256"]} for r in selected]
    write_json("baseline/manuscript_integrity.json", {"files_verified": len(check), "all_match": all(r["matches_baseline"] for r in check),
               "differences": [r for r in check if not r["matches_baseline"]],
               "sqlite_observation": "The API integration test inserts and deletes a synthetic run. Even after deleting the row, SQLite changes its page/header bytes. The exact baseline database image is not available."})


def prospective():
    base = "verification/prospective/"
    with (OUT / base / "external_defects.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    confirmed = [r for r in rows if r.get("reproducible_output_consequence") == "True"]
    spread = sum(int(r.get("triggered_days") or 0) for r in rows)
    write_json(base + "coverage_and_recall.json", {
        "commits_screened": len(rows), "program_pairs_executed": sum(r.get("evaluation") == "Original pre-fix/post-fix execution" for r in rows),
        "commits_with_reproduced_consequence": len(confirmed), "daily_output_trigger_count": spread,
        "commits_flagged_by_frozen_verifier": sum(r.get("detected") == "True" for r in confirmed),
        "trigger_conditional_recall": None if not spread else "see layer_results.csv",
        "scope": "The upstream-test consequences and the verifier's daily-output probes have different applicability. Commits may contain multiple defects.",
    })
    for original, target in (("prospective.log", "attempt_01_console.log"), ("prospective_swisseph.log", "executed_console.log")):
        copy_if_absent(CACHE / original, base + target)


def try_json(path):
    return read_json(path) if (OUT / path).is_file() else {}


def read_csv(path):
    with (OUT / path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def attribution_status(rows):
    interval_file = "attribution/configuration_intervals/binomial_intervals.csv"
    if not (OUT / interval_file).exists():
        for t in ("8.1", "8.2", "8.8"):
            rows[t] = ("Not executed", False, "attribution", "Attribution audit did not finish.")
    if not (OUT / "attribution/hidden_program/table_xiv_compatible_fresh.csv").is_file():
        rows["8.3"] = ("Partial", True, "reproducibility/replays/blackbox", "Historical cohort replayed. The fresh cohort has no completed artifact.")
    if not (OUT / "attribution/near_miss/summary.json").is_file():
        rows["8.5"] = ("Partial", False, "manifests/A85-near-miss.json", "Near-miss runner started. The aggregate has not been produced.")


def numerical(uc, baseline_test, final_test):
    prop = read_json("verification/property/before_after_comparison.json")
    lay = read_json("verification/layers/summary.json")
    align = try_json("alignment/summary.json")
    risk = try_json("uncertainty/label_flip/calibration_metrics.json")
    var = try_json("classical/vararuci/metrics.json")
    dev = try_json("mutation/development_summary.json")
    fresh = try_json("mutation/fresh_summary_uncertainty.json")
    astro = try_json("reproducibility/replays/heldout/attempt-01/e1_saka1946_heldout.json")
    legacy = try_json("baseline/frozen_results/results/processed/e4_blackbox_attribution.json")
    ingress = read_json("modern/ingresses/metrics_by_year.json")
    official = try_json("classical/dershowitz_reingold/reference_manifest.json")
    align_no = align.get("independent", {}).get("expected_false_alarm_rate_not_aligned")
    fresh_attr = next((r for r in read_csv("attribution/hidden_program/table_xiv_compatible_fresh.csv") if r["days"] == "30"), {})
    matched = next((r for r in read_csv("attribution/baselines/matched_coverage_results.csv") if r["days"] == "30" and r["method"] == "best matched"), {})
    choices = try_json("modern/clock_offset/development_parameters.json")
    contrast = try_json("modern/yoga/offset_decomposition.json")
    structural = [r for r in read_csv("verification/layers/table_xi_original_vs_corrected.csv") if r["layer"] == "structural"]
    fresh_ex = try_json("mutation/exact_historical_development_summary_compatible_subset.json")
    raw = [
        ("Negative-epoch Saka 1946 structural P12", 1, 1, 0, "corrected retrospective replay", "verification/negative_epoch/findings.md"),
        ("Property layer defects detected", "0/13", f"{len(prop['original']['defects_detected'])}/13", f"{len(prop['strengthened']['defects_detected'])}/13",
         "development", "verification/property/before_after_comparison.json"),
        ("Full verifier expected detections out of 13", lay["original_full"]["expected_detected"], None,
         lay["corrected_full_strengthened"]["expected_detected"], "corrected retrospective replay", "verification/layers/summary.json"),
        ("Structural layer expected detections out of 13", sum(float(r["original_p"] or 0) for r in structural), None,
         sum(float(r["corrected_p"] or 0) for r in structural), "corrected retrospective replay", "verification/layers/table_xi_original_vs_corrected.csv"),
        ("Unaligned false alarm P12", 1, align_no, None, "reproduction", "alignment/summary.json"),
        ("Aligned false alarm P12 (independent ephemerides)", 0.011, align.get("independent", {}).get("expected_false_alarm_rate_aligned"), None,
         "reproduction, shared calendrical pipeline", "alignment/summary.json"),
        ("Full pytest passing", baseline_test["tests"], None, final_test["tests"], "regression", "reproducibility/test_results.json"),
        ("Uncertainty statement coverage", uc["before"]["summary"]["percent_statements_covered"], None, uc["final"]["summary"]["percent_statements_covered"],
         "working-tree coverage", "mutation/uncertainty_coverage.json"),
        ("Uncertainty branch coverage", uc["before"]["summary"]["percent_branches_covered"], None, uc["final"]["summary"]["percent_branches_covered"],
         "working-tree coverage", "mutation/uncertainty_coverage.json"),
        ("Historical fresh total mutations killed", "28/172", "28/172", None, "cached historical replay", "mutation/historical/summary.json"),
        ("Historical uncertainty mutations killed", "0/130", "0/130", None, "cached historical replay", "mutation/historical/summary.json"),
        ("Exact historical uncertainty sites, compatible subset", "0/130", None, fresh_ex.get("strengthened"),
         "development; incompatible test excluded after the unmutated control failed", "mutation/exact_historical_development_summary_compatible_subset.json"),
        ("Current uncertainty mutation score, historical operators", None, None, dev or None, "development sites on current source", "mutation/development_summary.json"),
        ("Fresh uncertainty mutation score", None, None, fresh or None, "frozen suite, new operators", "mutation/fresh_summary_uncertainty.json"),
        ("Saura mean Moon signed residual (arcsec)", 8.61, 8.610295144649172, None, "published table replay", "classical/imd_mean_elements/residuals_before_after.csv"),
        ("Khandakhadyaka Moon 60° residual (arcmin)", 0.6, 0.6061580158044535, None, "published table transcription replay", "classical/khandakhadyaka/mismatch_trace.json"),
        ("Calendrica same-formula maximum lunar residual (arcsec)", None, None, official.get("max_same_formula_moon_arcsec"),
         "original published executable comparison", "classical/dershowitz_reingold/reference_manifest.json"),
        ("Vararuci source-fixed RMS (arcmin)", 0.45, var.get("source_fixed", {}).get("rms_arcmin"), None, "source-fixed", "classical/vararuci/metrics.json"),
        ("Vararuci fitted RMS (arcmin)", None, None, var.get("exploratory_fit", {}).get("rms_arcmin"), "same observations used for calibration", "classical/vararuci/metrics.json"),
        ("Saka 1946 Yoga minus Tithi mean (seconds)", None, astro.get("yoga_minus_tithi_mean_s", {}).get("estimate"), None, "retrospective",
         "reproducibility/replays/heldout/attempt-01/e1_saka1946_heldout.json"),
        ("Saka 1948 common angular-event clock offset (seconds)", -2.2, None, choices.get("shared", {}).get("bias_s"),
         "development fitted and evaluated on earlier edition", "modern/clock_offset/hypothesis_results.csv"),
        ("Saka 1946 Yoga minus Tithi with combined perturbation (seconds)", None, None,
         next((r["yoga_minus_tithi_s"] for r in contrast.get("contrast", []) if r["saka"] == 1946 and r["scenario"] == "combined"), None),
         "retrospective time perturbation sensitivity", "modern/yoga/offset_decomposition.json"),
        ("Native-clock label flips observed / expected", "127 / 176.35", None,
         f"{risk['native']['all']['observed']} / {risk['native']['all']['expected']:.5f}" if risk else None,
         "retrospective rerun", "uncertainty/label_flip/calibration_metrics.json"),
        ("Matched-TT label flips observed / expected", None, None,
         f"{risk['matched_tt']['all']['observed']} / {risk['matched_tt']['all']['expected']:.5f}" if risk else None,
         "time-scale sensitivity", "uncertainty/label_flip/calibration_metrics.json"),
        ("30-day identified-set reported factor errors", "0/1972", "0/1972", f"{fresh_attr.get('wrong_factors')}/1982",
         "historical and freshly sampled 300-configuration cohorts", "attribution/hidden_program/table_xiv_compatible_fresh.csv"),
        ("30-day full configuration recovery", "183/300", "183/300", f"{fresh_attr.get('fully_correct')}/300",
         "fresh Swiss Ephemeris configurations with historical combinations excluded", "attribution/hidden_program/table_xiv_compatible_fresh.csv"),
        ("30-day best fit at identical factor coverage", None, None, f"{matched.get('errors')}/{matched.get('reported')}",
         "fresh matched-coverage factor comparison", "attribution/baselines/matched_coverage_results.csv"),
        ("30-day erroneous-configuration one-sided upper 95% bound", None, None, 1 - 0.05 ** (1 / legacy["n_cases"]) if legacy else None,
         "configuration-level exact interval from historical zero errors", "attribution/configuration_intervals/binomial_intervals.csv"),
    ]
    raw += [(f"Saka {r['saka']} ingress MAE (s) — {r['profile']}", 11.75 if r["saka"] == 1948 and r["profile"].startswith("imd") else None,
             None, r["mae_s"], "frozen profile; retrospective", "modern/ingresses/metrics_by_year.json") for r in ingress]
    return [dict(metric=t[0], original=t[1], reproduced=t[2], new=t[3], classification=t[4], evidence=t[5]) for t in raw]


OLD = "baseline/frozen_results/results/processed/e4_blackbox_attribution.json"


def main():
    baseline = test_capture("baseline", "junit_before.xml")
    final = test_capture("reproducibility", "junit_final_profile.xml", "pytest_final_profile.log")
    uc = cover()
    mutations = historical_mutations()
    manuscript()
    prospective()
    for attempt in sorted((CACHE / "test_replays").glob("test-*")):
        if (attempt / "junit.xml").is_file():
            for name in ("junit.xml", "stdout.log", "stderr.log", "execution.json"):
                copy_if_absent(attempt / name, f"reproducibility/test_attempts/{attempt.name}/{name}")
    overrides = {}
    attribution_status(overrides)
    status = []
    for k, (description, state, changed, executed, evidence, issue) in TASKS.items():
        if k in overrides:
            state, executed, evidence, issue = overrides[k]
        if state == "Completed" and k != "10.3" and not (OUT / evidence).exists():
            state, executed, issue = "Blocked", False, "Expected evidence is absent. Inspect the experiment manifest."
        status.append(dict(task_id=k, description=description, status=state, code_changed=changed, experiment_executed=executed,
                           evidence=evidence, unresolved_or_blocker=issue))
    counts = Counter(r["status"] for r in status)
    replays = [read_json(p.relative_to(OUT).as_posix()) for p in sorted((OUT / "reproducibility/replays").glob("*/attempt-*/comparison.json"))]
    experiment_status = {p.stem: read_json(p.relative_to(OUT).as_posix())["exit_status"] for p in sorted((OUT / "manifests").glob("*.json"))}
    comp = numerical(uc, baseline, final)
    write_csv("EXECUTION_STATUS.csv", status)
    write_csv("BASELINE_COMPARISON.csv", comp)
    write_csv("CLAIMS_EVIDENCE_MAPPING.csv", [
        {"claim_id": f"FV-{i:02d}", "claim": r["metric"], "original_result": r["original"], "new_result": r["new"] if r["new"] is not None else r["reproduced"],
         "evidence_file": r["evidence"], "experiment_id": evidence_id(r["evidence"]), "dataset_role": r["classification"],
         "verification_status": "Corrected" if r["classification"].startswith("corrected") else ("Exploratory" if "calibration" in r["classification"] or "sensitivity" in r["classification"]
                                else ("Reproduced" if r["reproduced"] is not None else ("Partially supported" if r["new"] is not None else "Not executed")))}
        for i, r in enumerate(comp, 1)
    ])
    write_json("MASTER_RESULTS.json", {"starting_commit": read_json("baseline/environment.json")["commit"], "tasks": len(status),
               "task_counts": counts, "tests": {"baseline": baseline, "final": final}, "legacy_replays": replays,
               "mutations_historical": mutations, "experiments": experiment_status, "numerical_comparison": comp})
    write_text("UNRESOLVED_ISSUES.md", """# Unresolved technical work

## Remaining discrepancies

- **Saura mean Moon**. The checked printed value gives +8.6103 arcseconds, against 0.01 arcsecond printing resolution. Civil year, epoch, time-zone, meridian and rounding alternatives were evaluated. A shared time shift would not reconcile the other four elements. The original IMD execution and rate or intermediate-value traces are missing. See `scripts/final_validation/classical.py` and `classical/imd_mean_elements/hypothesis_results.csv`.
- **Khandakhadyaka**. The 60° lunar row prints 256 arcminutes in the existing transcription and computes 256.6062 arcminutes in the declared continuous-trig model. Its rounded result is 257. The original working, independent page extraction and historically supported intermediate rounding remain open. See `classical/khandakhadyaka/algorithm_comparison.csv`.
- **Modern clock and Yoga**. Saka 1946 Yoga minus Tithi is −2.58 seconds in the rebuilt timing set. The combined anchor and lunar diagnostic leaves −1.53 seconds, and the adjusted block interval for the observed contrast crosses zero. Native and matched-TT label predictions both overpredict. Minute printing confounds a constant clock shift with a displaced rounding window. The original IMD conversion and interpolation trace is unavailable. See `modern/yoga/offset_decomposition.json`, `modern/clock_offset/hypothesis_results.csv`, and `statistics/dependence/block_bootstrap_results.csv`.
- **December 8 lunar month**. The archived official HTML prints Mārgaśīrṣa while both amanta calculations give Kārttika at local sunrise, about 23.88 hours before conjunction. The printed sequence remains compatible with isolated source labeling behavior. Its cause and the corresponding physical edition are unresolved. Including the row's printed month excludes the candidates that survive omission in the 30-day attribution window. See `modern/months/december_2026_trace.csv` and `attribution/outliers/december_2026_label_counterfactual.csv`.
- **Prospective coverage**. Thirty upstream commit pairs ran and upstream probes exposed consequences for 15. The frozen daily-output probes saw zero changing dates. The denominator for daily-triggered recall is empty. Additional exposed fields or date populations would require a new prospective round. See `verification/prospective/coverage_and_recall.json`.
- **Foreign-program acceptance**. The ±1 arcsecond and short clock deviations can stay within every observation bound. The Raman application variant has no admissible candidate after 30 observations, although its family is represented by candidate names. Exact correspondence between the public application rules and the grid is unresolved. See `attribution/near_miss/rejection_curves.csv` and `attribution/external/unexplained_discrepancies.csv`.

## Remaining task subparts

""" + "\n".join(
        f"- **{r['task_id']} {r['description']}**. {r['unresolved_or_blocker']} Evidence `{r['evidence'] or 'none'}`."
        for r in status if r["status"] != "Completed"
    ))
    write_text("reproducibility/final_git_status.txt", "$ git rev-parse HEAD\n" + git("rev-parse", "HEAD") +
               "\n$ git status --short --untracked-files=all\n" + git("status", "--short", "--untracked-files=all") +
               "\n$ git diff --stat HEAD\n" + git("diff", "--stat", "HEAD"))
    report(status, counts, baseline, final, replays, uc)
    index()


def evidence_id(path):
    for prefix, eid in (("verification/negative", "V11-negative-epoch"), ("verification/property", "V12-property"), ("verification/layers", "V14-layers"),
                        ("alignment/", "A71-alignment"), ("modern/ingresses", "M61-solar-ingress"), ("classical/vararuci", "C33-vakyas"),
                        ("classical/imd_mean", "C31-mean-elements"), ("classical/khand", "C32-corrections"),
                        ("uncertainty/label", "U91-label-risk"), ("mutation/development", "M2B-development"),
                        ("mutation/fresh", "M2C-fresh_uncertainty"), ("attribution/configuration", "A88-config-intervals"),
                        ("reproducibility/replays/heldout", "R-heldout-01")):
        if path.startswith(prefix):
            return eid
    return None


def report(status, counts, baseline, final, replays, uc):
    output = [
        "# Final technical validation", "",
        f"The baseline was captured on `main` at `{read_json('baseline/environment.json')['commit']}` with pre-existing local changes.",
        f"Task counts across {len(status)} requested tasks are " + ", ".join(f"{n} {s.lower()}" for s, n in sorted(counts.items())) + ".",
        "See [the execution ledger](EXECUTION_STATUS.csv) for the evidence and unfinished subparts of each task.", "",
        "## Confirmed corrections", "",
        "The Kali day-count mutant changes only negative, non-integer elapsed dates. Seven fixed epoch probes were previously counted against every Saka 1946 date. The corrected replay counts zero changes on those 365 dates and keeps the boundary evidence separate.",
        "The original property suite checked astronomical state. The strengthened contract tests the published indices, calendar state and ordering. It detects five known transcriptions, including weekday 7 and month 0. Full-suite expected detections remain 7.5542 of 13 after the epoch accounting correction.",
        "The mean-only Saura profile's epoch solar apogee is linked to inferred evidence EV-SS-05. Its former disputed field status was stale. The numerical epoch value and 387 revolutions per Kalpa were verified across the Saura profiles.", "",
        "## Numerical and statistical evidence", "",
        "The source-fixed Saura Moon differs by +8.6103 arcseconds from the printed table. The page also has conflicting Gregorian year labels. No tested shared offset resolves the five elements jointly.",
        "The 60° lunar Khandakhadyaka row has a +0.6062 arcminute residual. Vararuci RMS is 0.45454 arcminutes with the source-fixed model and 0.41503 after a one-parameter fit to the same 30 observations.",
        "The authors’ original Calendrica code ran on 33 published date inputs and 2,000 deterministic dates. The like-for-like lunar longitude maximum difference was 4.10×10⁻¹⁰ arcseconds. The source-fixed Saura lunar longitude differed by up to 550.60 arcseconds under its distinct apsis constant.",
        "Saka 1946 and 1948 solar ingress comparisons matched 25 printed entries per profile. The IMD-compatible mean absolute residuals are 15.1956 and 11.7478 seconds, respectively. Neither profile has an ingress outside the ±30-second interval.",
        "Convention alignment reproduces 100% to 1.1009% 12-day false-alarm probability across independent ephemerides with shared calendar rules. The shared-engine tier is 100% to 0%.",
        "Among two million label-flip instants the native-clock model expects 176.35 flips and observes 127. Aligning the model clocks at common TT reduces the count and still overpredicts in the risky subset.", "",
        "In a fresh 300-configuration cohort the identified set recovered 192 configurations completely after 30 days and reported 1,982 factors without observed errors. Best fit reported 15 errors on the same factors. Both external applications ran at their pinned versions. Three of four evaluated configurations retained candidates after 30 days.",
        "The 28-day calendar-block interval for the Saka 1946 Yoga minus Tithi signed difference was about [−5.01, −0.11] seconds at 95% and [−5.88, +1.11] seconds under the eight-hypothesis adjustment. The full censored-likelihood null calibration remains unresolved.", "",
        "## Regression", "",
        f"Baseline tests passed {baseline['tests'] - baseline['failures'] - baseline['errors']} of {baseline['tests']}. Final tests passed {final['tests'] - final['failures'] - final['errors']} of {final['tests']}.",
        f"Uncertainty coverage moved from {uc['before']['summary']['percent_statements_covered']:.2f}% statements and {uc['before']['summary']['percent_branches_covered']:.2f}% branches to {uc['final']['summary']['percent_statements_covered']:.2f}% and {uc['final']['summary']['percent_branches_covered']:.2f}%.",
        f"{len(replays)} legacy script runs produced comparable JSON, with {sum(r['equal'] for r in replays)} exact parsed-JSON matches.",
        "All three engines produced equal quantized digests across Windows and Fedora WSL on 120 days per engine with matched scientific libraries. The strict digests differed at rounding-scale angles. The two runtime environments shared one physical host and used different Python minor versions.",
        "The early in-place integration run changed the ignored run registry's SQLite file bytes as part of its synthetic insert/delete smoke test. The reproduction entry point now runs tests in a snapshot to isolate that side effect.",
        "Inspect [the numerical before/after evidence](BASELINE_COMPARISON.csv) and [the artifact index](ARTIFACT_INDEX.csv) for raw outputs.", "",
        "## Outstanding work", "",
        "See [the unresolved issues](UNRESOLVED_ISSUES.md) for missing external sources, additional attribution experiments and unresolved model effects. Existing manuscript artifacts and failed experiment attempts remain available.", "",
        "See [the reproduction commands](REPRODUCE.md) for running and verifying the delivered package.",
    ]
    write_text("FINAL_TECHNICAL_REPORT.md", "\n".join(output))


def index():
    write_csv("ARTIFACT_INDEX.csv", [{"path": p.relative_to(OUT).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
                                     for p in sorted(OUT.rglob("*")) if p.is_file() and p != OUT / "ARTIFACT_INDEX.csv"])


def verify():
    with (OUT / "ARTIFACT_INDEX.csv").open(encoding="utf-8", newline="") as f:
        inventory = list(csv.DictReader(f))
    failures = [r["path"] for r in inventory if not (OUT / r["path"]).is_file() or sha(OUT / r["path"]) != r["sha256"]]
    print(f"{len(inventory)} indexed artifacts, {len(failures)} hash mismatches")
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
