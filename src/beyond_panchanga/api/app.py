"""FastAPI research workbench backend exposing immutable runs, source provenance, verification, attribution, and uncertainty APIs."""
from __future__ import annotations

import csv
import io
import json
import platform
import uuid
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from beyond_panchanga.astronomy import get_engine, list_engines
from beyond_panchanga.attribution import run_compatibility_attribution
from beyond_panchanga.benchmark import (
    run_all_experiments,
    run_e1_source_conformance,
    run_e2_differential,
    run_e3_fault_injection,
    run_e4_attribution,
    run_e5_boundary_sensitivity,
    run_e6_extensibility,
    run_e7_reproducibility_performance,
)
from beyond_panchanga.calendar import evaluate_civil_day, evaluate_instant_elements
from beyond_panchanga.events import (
    find_conjunctions,
    find_local_sunrise_sunset,
    find_nakshatra_boundaries,
    find_solar_ingresses,
    find_tithi_boundaries,
    find_yoga_boundaries,
)
from beyond_panchanga.profiles import CalendarProfile, ProfileRegistry
from beyond_panchanga.provenance import (
    RunArchiveStore,
    RunManifest,
    get_git_commit,
    load_evidence_ledger,
    now_utc_iso,
    sha256_file,
)
from beyond_panchanga.reporting import generate_all_tables_and_figures
from beyond_panchanga.time import Location, gregorian_to_jd, load_benchmark_locations
from beyond_panchanga.uncertainty import (
    discrete_convention_scenarios,
    evaluate_boundary_instability,
    historical_parameter_interval_sweep,
    solver_tolerance_sweep,
    sunrise_coordinate_gum_sensitivity,
)
import sys
from beyond_panchanga.verification import FAULT_CATALOG, run_metamorphic_suite

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from worker.job_runner import LocalJobWorker

app = FastAPI(
    title="Beyond Panchanga Research Workbench API",
    version="0.1.0",
    description="Variant-aware, source-grounded Indian calendrical reconstruction, verification, and discrepancy attribution API.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _registry() -> ProfileRegistry:
    return ProfileRegistry(ROOT / "data" / "profiles")


def _store() -> RunArchiveStore:
    return RunArchiveStore(ROOT)


_WORKER = LocalJobWorker(ROOT)


class ReconstructionRequest(BaseModel):
    profile_a_id: str
    engine_a_id: str
    profile_b_id: str
    engine_b_id: str
    date_iso: str = "2026-03-22"
    ist_hour: float = 6.0
    location_id: str = "IMD_Central_Station"
    custom_location: Location | None = None
    include_modern_ref: bool = True
    is_exploratory: bool = True


class AttributionRequest(BaseModel):
    profile_a_id: str
    profile_b_id: str
    event_type: str = "tithi_boundary"
    date_iso: str = "2026-03-22"
    location_id: str = "IMD_Central_Station"


class UncertaintyRequest(BaseModel):
    profile_id: str = "imd_pac_variable_ayanamsa_de440_v1"
    date_iso: str = "2026-03-22"
    location_id: str = "IMD_Central_Station"
    coord_sigma_arcmin: float = 1.0
    perturbation_seconds: float = 60.0


class DiscrepancyAnalyzeRequest(BaseModel):
    run_a_id: str | None = None
    run_b_id: str | None = None
    profile_a_id: str = "arya_paksa_commentary_v1"
    profile_b_id: str = "saura_paksa_burgess_v1"
    event_type: str = "tithi_boundary"
    date_iso: str = "2026-03-22"
    location_id: str = "IMD_Central_Station"


def _resolve_location(location_id: str, custom: Location | None = None) -> Location:
    if custom is not None:
        return custom
    locs = load_benchmark_locations(ROOT)
    if location_id not in locs:
        raise HTTPException(status_code=404, detail=f"Unknown location_id: {location_id}")
    return locs[location_id]


@app.get("/api/health")
def get_health() -> dict[str, Any]:
    de_man_path = ROOT / "data" / "external_manifests" / "de440s_manifest.json"
    imd_man_path = ROOT / "data" / "external_manifests" / "imd_1948se_manifest.json"
    lock_path = ROOT / "uv.lock"
    return {
        "status": "ok",
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "git_commit": get_git_commit(ROOT),
        "lockfile_sha256": sha256_file(lock_path) if lock_path.exists() else None,
        "de440s_manifest": json.loads(de_man_path.read_text(encoding="utf-8")) if de_man_path.exists() else None,
        "imd_1948se_manifest": json.loads(imd_man_path.read_text(encoding="utf-8")) if imd_man_path.exists() else None,
    }


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    reg = _registry()
    profs = reg.list_profiles()
    unresolved_profiles = [p.profile_id for p in profs if p.completeness_summary()["unresolved_paths"]]
    ledger = load_evidence_ledger(ROOT)
    runs = _store().list_runs(limit=25)
    golden_daily = ROOT / "data" / "golden_vectors" / "imd_1948se_daily.json"
    golden_count = len(json.loads(golden_daily.read_text(encoding="utf-8"))) if golden_daily.exists() else 0
    proc_path = ROOT / "results" / "processed" / "all_experiments_summary.json"
    exp_summary = json.loads(proc_path.read_text(encoding="utf-8")) if proc_path.exists() else None
    return {
        "project_title": "Beyond Panchanga Calculation",
        "research_question": (
            "Can a source-grounded computational framework reconstruct selected Indian lunisolar calendar profiles, "
            "verify implementations, attribute discrepancies via admissible transitions, and separate discrete convention variation from uncertainty?"
        ),
        "health": {
            "total_profiles": len(profs),
            "profiles_with_unresolved_fields": len(unresolved_profiles),
            "unresolved_profile_ids": unresolved_profiles,
            "evidence_assertions_count": len(ledger),
            "documented_assertions_count": sum(1 for a in ledger if a.status.value == "documented"),
            "golden_vectors_count": golden_count,
            "archived_runs_count": len(runs),
            "experiments_completed": sorted(exp_summary.keys()) if exp_summary else [],
        },
        "profiles_summary": [
            {
                "profile_id": p.profile_id,
                "version": p.version,
                "tradition_label": p.tradition_label,
                "profile_type": p.profile_type.value,
                "status": p.status.value,
                "completeness": p.completeness_summary(),
                "content_sha256": p.content_hash(),
            }
            for p in profs
        ],
        "recent_runs": [r.model_dump() for r in runs[:8]],
        "experiments_summary": exp_summary,
    }


@app.get("/api/profiles")
def api_list_profiles() -> list[dict[str, Any]]:
    reg = _registry()
    return [
        {
            "profile_id": p.profile_id,
            "version": p.version,
            "tradition_label": p.tradition_label,
            "profile_type": p.profile_type.value,
            "status": p.status.value,
            "valid_year_range": p.valid_year_range,
            "default_engine": p.default_engine,
            "coupled_parameter_bundle_id": p.coupled_parameter_bundle_id,
            "completeness": p.completeness_summary(),
            "content_sha256": p.content_hash(),
        }
        for p in reg.list_profiles()
    ]


@app.get("/api/profiles/{profile_id}")
@app.get("/api/profiles/{profile_id}/{version}")
def api_get_profile(profile_id: str, version: str | None = None) -> dict[str, Any]:
    reg = _registry()
    try:
        prof = reg.get(profile_id, version)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    ledger = [a.model_dump() for a in load_evidence_ledger(ROOT) if a.profile_id == prof.profile_id]
    return {
        "profile": prof.model_dump(mode="json"),
        "completeness": prof.completeness_summary(),
        "content_sha256": prof.content_hash(),
        "evidence_assertions": ledger,
    }


@app.post("/api/profiles/validate")
def api_validate_profile(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        prof = CalendarProfile.model_validate(payload)
        return {"valid": True, "completeness": prof.completeness_summary(), "content_sha256": prof.content_hash()}
    except Exception as exc:
        return {"valid": False, "error": str(exc)}


@app.post("/api/profiles")
def api_create_profile(payload: dict[str, Any]) -> dict[str, Any]:
    reg = _registry()
    try:
        prof = reg.create_new_version(payload)
        return {"created": True, "profile_id": prof.profile_id, "version": prof.version, "content_sha256": prof.content_hash()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/compatibility-graph")
def api_get_compatibility_graph() -> dict[str, Any]:
    reg = _registry()
    assert reg.graph is not None
    return reg.graph.model_dump(mode="json")


@app.get("/api/sources")
def api_list_sources() -> dict[str, Any]:
    ledger = [a.model_dump() for a in load_evidence_ledger(ROOT)]
    bib_text = (ROOT / "research" / "source_register" / "bibliography.bib").read_text(encoding="utf-8")
    passages_dir = ROOT / "research" / "source_register" / "source_passages"
    passages = [
        {"id": p.stem, "filename": p.name, "content": p.read_text(encoding="utf-8")}
        for p in sorted(passages_dir.glob("*.md"))
    ]
    prior_art_path = ROOT / "research" / "novelty_audit" / "prior_art_matrix.csv"
    prior_art = list(csv.DictReader(prior_art_path.open(encoding="utf-8"))) if prior_art_path.exists() else []
    search_log_path = ROOT / "research" / "novelty_audit" / "search_log.csv"
    search_log = list(csv.DictReader(search_log_path.open(encoding="utf-8"))) if search_log_path.exists() else []
    return {
        "evidence_assertions": ledger,
        "bibliography_bibtex": bib_text,
        "passages": passages,
        "prior_art_matrix": prior_art,
        "search_log": search_log,
    }


@app.get("/api/engines")
def api_list_engines() -> dict[str, Any]:
    internal = [e.capabilities().model_dump() for e in list_engines(ROOT)]
    ext_path = ROOT / "research" / "source_register" / "engine_capability_matrix.csv"
    matrix = list(csv.DictReader(ext_path.open(encoding="utf-8"))) if ext_path.exists() else []
    return {"internal_engines": internal, "capability_matrix": matrix}


@app.get("/api/locations")
def api_list_locations() -> list[dict[str, Any]]:
    return [loc.model_dump() for loc in load_benchmark_locations(ROOT).values()]


@app.post("/api/reconstruction/validate")
def api_validate_reconstruction(req: ReconstructionRequest) -> dict[str, Any]:
    reg = _registry()
    pa = reg.get(req.profile_a_id)
    pb = reg.get(req.profile_b_id)
    ea = get_engine(req.engine_a_id, ROOT)
    eb = get_engine(req.engine_b_id, ROOT)
    align_a = ea.check_profile_alignment(pa)
    align_b = eb.check_profile_alignment(pb)
    return {
        "alignment_a": align_a.model_dump(),
        "alignment_b": align_b.model_dump(),
        "both_executable": align_a.is_compatible and align_b.is_compatible,
    }


@app.post("/api/runs")
def api_submit_reconstruction_run(req: ReconstructionRequest) -> dict[str, Any]:
    reg = _registry()
    store = _store()
    loc = _resolve_location(req.location_id, req.custom_location)
    pa = reg.get(req.profile_a_id)
    pb = reg.get(req.profile_b_id)
    ea = get_engine(req.engine_a_id, ROOT)
    eb = get_engine(req.engine_b_id, ROOT)

    align_a = ea.check_profile_alignment(pa)
    align_b = eb.check_profile_alignment(pb)
    if not align_a.is_compatible or not align_b.is_compatible:
        raise HTTPException(
            status_code=400,
            detail={"message": "Engine/profile configuration mismatch", "align_a": align_a.model_dump(), "align_b": align_b.model_dump()},
        )

    y, m, d = map(int, req.date_iso.split("-"))
    greg_d = date(y, m, d)
    jd_instant = gregorian_to_jd(y, m, float(d)) - loc.utc_offset_hours / 24.0 + req.ist_hour / 24.0

    day_a = evaluate_civil_day(ea, pa, greg_d, loc)
    day_b = evaluate_civil_day(eb, pb, greg_d, loc)
    inst_a = evaluate_instant_elements(ea, pa, jd_instant)
    inst_b = evaluate_instant_elements(eb, pb, jd_instant)

    # Phase curve across 48h window centered on date for interactive Event/Phase Inspector
    jd_0h = gregorian_to_jd(y, m, float(d)) - loc.utc_offset_hours / 24.0
    hours = np.linspace(0.0, 36.0, 73)
    curve = []
    for h in hours:
        t_j = jd_0h + float(h) / 24.0
        sa = ea.compute_state(pa, t_j)
        sb = eb.compute_state(pb, t_j)
        curve.append({
            "ist_hour": float(h),
            "jd_ut": t_j,
            "elong_a_deg": sa.elongation_deg,
            "elong_b_deg": sb.elongation_deg,
            "moon_sid_a_deg": sa.moon_sidereal_lon_deg,
            "moon_sid_b_deg": sb.moon_sidereal_lon_deg,
        })

    # Optional Modern DE440s reference strip
    modern_ref = None
    if req.include_modern_ref:
        ref_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")
        ref_eng = get_engine("skyfield_de440s", ROOT)
        ref_day = evaluate_civil_day(ref_eng, ref_prof, greg_d, loc)
        modern_ref = ref_day.model_dump()

    # Check if IMD golden vector exists for this date
    golden_path = ROOT / "data" / "golden_vectors" / "imd_1948se_daily.json"
    imd_golden_match = None
    if golden_path.exists():
        for row in json.loads(golden_path.read_text(encoding="utf-8")):
            if row["gregorian_date"] == req.date_iso:
                imd_golden_match = row
                break

    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    event_rows = []
    for label, day_rec in (("A", day_a), ("B", day_b)):
        for ev in day_rec.tithi_transitions_in_day + day_rec.nakshatra_transitions_in_day + day_rec.yoga_transitions_in_day:
            r = ev.model_dump()
            r["side"] = label
            event_rows.append(r)
    events_df = pd.DataFrame(event_rows)

    summary = {
        "run_id": run_id,
        "date_iso": req.date_iso,
        "location": loc.model_dump(),
        "alignment_a": align_a.model_dump(),
        "alignment_b": align_b.model_dump(),
        "day_a": day_a.model_dump(),
        "day_b": day_b.model_dump(),
        "instant_a": inst_a.model_dump(),
        "instant_b": inst_b.model_dump(),
        "modern_reference": modern_ref,
        "imd_golden_record": imd_golden_match,
        "phase_curve": curve,
    }
    lock_path = ROOT / "uv.lock"
    manifest = RunManifest(
        run_id=run_id,
        created_at_utc=now_utc_iso(),
        experiment_id="INTERACTIVE_RECONSTRUCTION",
        is_exploratory=req.is_exploratory,
        profile_ids_and_hashes={
            f"{pa.profile_id}@{pa.version}": pa.content_hash(),
            f"{pb.profile_id}@{pb.version}": pb.content_hash(),
        },
        engine_ids_and_versions={ea.engine_id: ea.version, eb.engine_id: eb.version},
        code_git_commit=get_git_commit(ROOT),
        lockfile_sha256=sha256_file(lock_path) if lock_path.exists() else "unlocked",
        python_version=platform.python_version(),
        ephemeris_manifest={"kernel": "de440s.bsp"},
        solver_config={"solver": "brentq", "xtol_days": 1e-9},
        inputs_summary=req.model_dump(),
    )
    saved = store.save_run(manifest, events_df=events_df if not events_df.empty else None, extra_json=summary)
    return {"manifest": saved.model_dump(), "summary": summary}


@app.get("/api/runs")
def api_list_runs() -> list[dict[str, Any]]:
    return [r.model_dump() for r in _store().list_runs(limit=100)]


@app.get("/api/runs/{run_id}")
def api_get_run(run_id: str) -> dict[str, Any]:
    store = _store()
    m = store.get_run(run_id)
    if m is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return {"manifest": m.model_dump(), "summary": store.get_run_summary(run_id)}


@app.get("/api/runs/{run_id}/events")
def api_get_run_events(run_id: str) -> list[dict[str, Any]]:
    return _store().get_run_events(run_id)


@app.get("/api/runs/{run_id}/artifacts")
def api_get_run_artifacts(run_id: str) -> list[dict[str, Any]]:
    m = _store().get_run(run_id)
    if m is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return [a.model_dump() for a in m.output_artifacts]


@app.post("/api/discrepancies/analyze")
def api_analyze_discrepancy(req: DiscrepancyAnalyzeRequest) -> dict[str, Any]:
    reg = _registry()
    loc = _resolve_location(req.location_id)
    y, m, d = map(int, req.date_iso.split("-"))
    jd = gregorian_to_jd(y, m, float(d)) + 0.25
    case_id = f"DISC-{uuid.uuid4().hex[:8].upper()}"
    attr = run_compatibility_attribution(
        reg, ROOT, case_id, req.profile_a_id, req.profile_b_id, req.event_type, jd, loc
    )
    payload = attr.model_dump(mode="json")
    payload["run_a"] = req.run_a_id or req.profile_a_id
    payload["run_b"] = req.run_b_id or req.profile_b_id
    _store().save_discrepancy(case_id, payload["run_a"], payload["run_b"], payload)
    return payload


@app.get("/api/discrepancies")
def api_list_discrepancies() -> list[dict[str, Any]]:
    return _store().list_discrepancies(limit=50)


@app.post("/api/attribution/runs")
def api_run_attribution(req: AttributionRequest) -> dict[str, Any]:
    reg = _registry()
    loc = _resolve_location(req.location_id)
    y, m, d = map(int, req.date_iso.split("-"))
    jd = gregorian_to_jd(y, m, float(d)) + 0.25
    res = run_compatibility_attribution(
        reg, ROOT, f"ATTR-{uuid.uuid4().hex[:8].upper()}", req.profile_a_id, req.profile_b_id, req.event_type, jd, loc
    )
    return res.model_dump(mode="json")


@app.post("/api/uncertainty/runs")
def api_run_uncertainty(req: UncertaintyRequest) -> dict[str, Any]:
    reg = _registry()
    loc = _resolve_location(req.location_id)
    prof = reg.get(req.profile_id)
    eng = get_engine(prof.default_engine, ROOT)
    y, m, d = map(int, req.date_iso.split("-"))
    jd_0h = gregorian_to_jd(y, m, float(d)) - loc.utc_offset_hours / 24.0

    rise, _ = find_local_sunrise_sunset(eng, prof, y, m, d, loc)
    t_bounds = find_tithi_boundaries(eng, prof, jd_0h, jd_0h + 1.5, loc.location_id)
    jd_anchor = t_bounds[0].jd_ut if t_bounds else rise.jd_ut

    tol = [x.model_dump() for x in solver_tolerance_sweep(eng, prof, jd_anchor, loc.location_id)]
    gum = sunrise_coordinate_gum_sensitivity(eng, prof, y, m, d, loc, req.coord_sigma_arcmin).model_dump()
    intervals = [x.model_dump() for x in historical_parameter_interval_sweep(eng, prof, jd_anchor, loc.location_id)]

    # Margin sweep around sunrise / boundary
    offsets_min = [1.0, 5.0, 15.0, 30.0, 60.0, 180.0, 360.0]
    boundary_curve = [
        evaluate_boundary_instability(eng, prof, jd_anchor - off / 1440.0, req.perturbation_seconds).model_dump()
        for off in offsets_min
    ]
    scenarios = []
    if prof.profile_type.value == "modern_reference":
        scenarios = [
            x.model_dump()
            for x in discrete_convention_scenarios(
                eng,
                [reg.get("imd_pac_variable_ayanamsa_de440_v1"), reg.get("modern_de440_generic_0833_v1")],
                y,
                m,
                d,
                loc,
            )
        ]
    else:
        scenarios = [
            x.model_dump()
            for x in discrete_convention_scenarios(
                get_engine("siddhanta_exact", ROOT),
                [reg.get("arya_paksa_commentary_v1"), reg.get("ardharatrike_paksa_v1"), reg.get("saura_paksa_burgess_v1")],
                y,
                m,
                d,
                loc,
            )
        ]

    return {
        "profile_id": prof.profile_id,
        "engine_id": eng.engine_id,
        "date_iso": req.date_iso,
        "location": loc.model_dump(),
        "tolerance_sweeps": tol,
        "gum_location_sensitivity": gum,
        "parameter_intervals": intervals,
        "boundary_instability_curve": boundary_curve,
        "discrete_scenarios": scenarios,
    }


@app.get("/api/verification/summary")
def api_verification_summary() -> dict[str, Any]:
    reg = _registry()
    locs = load_benchmark_locations(ROOT)
    central = locs["IMD_Central_Station"]
    de440 = get_engine("skyfield_de440s", ROOT)
    imd_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    jd_test = gregorian_to_jd(2026, 3, 22.0) + 0.25
    mrs = [vars(m) for m in run_metamorphic_suite(de440, imd_prof, jd_test, central)]
    e3_df_path = ROOT / "results" / "raw" / "EXP-E3-FAULT-INJECTION" / "events.parquet"
    fault_matrix = pd.read_parquet(e3_df_path).to_dict(orient="records") if e3_df_path.exists() else []
    proc_path = ROOT / "results" / "processed" / "all_experiments_summary.json"
    e3_sum = json.loads(proc_path.read_text(encoding="utf-8")).get("E3") if proc_path.exists() else None
    return {
        "fault_catalog": [vars(f) for f in FAULT_CATALOG],
        "live_metamorphic_checks": mrs,
        "e3_summary": e3_sum,
        "fault_matrix": fault_matrix,
    }


@app.post("/api/verification/runs")
def api_run_verification() -> dict[str, Any]:
    def _task() -> dict[str, Any]:
        return run_e3_fault_injection(ROOT, _registry(), _store())

    return _WORKER.submit("verification_e3", {"suite": "E3_fault_injection"}, _task)


@app.get("/api/experiments")
def api_get_experiments() -> dict[str, Any]:
    proc_path = ROOT / "results" / "processed" / "all_experiments_summary.json"
    summary = json.loads(proc_path.read_text(encoding="utf-8")) if proc_path.exists() else {}
    proto = (ROOT / "research" / "experimental_protocol.md").read_text(encoding="utf-8")
    return {"protocol_markdown": proto, "summary": summary, "jobs": _WORKER.list_jobs(20)}


@app.post("/api/experiments/{exp_id}/runs")
def api_launch_experiment(exp_id: str) -> dict[str, Any]:
    runners = {
        "E1": lambda: run_e1_source_conformance(ROOT, _registry(), _store()),
        "E2": lambda: run_e2_differential(ROOT, _registry(), _store()),
        "E3": lambda: run_e3_fault_injection(ROOT, _registry(), _store()),
        "E4": lambda: run_e4_attribution(ROOT, _registry(), _store()),
        "E5": lambda: run_e5_boundary_sensitivity(ROOT, _registry(), _store()),
        "E6": lambda: run_e6_extensibility(ROOT, _registry(), _store()),
        "E7": lambda: run_e7_reproducibility_performance(ROOT, _registry(), _store()),
        "ALL": lambda: _run_all_and_export(),
    }
    if exp_id not in runners:
        raise HTTPException(status_code=404, detail=f"Unknown experiment_id: {exp_id}")

    def _run_all_and_export() -> dict[str, Any]:
        res = run_all_experiments(ROOT, reset_db=True)
        generate_all_tables_and_figures(ROOT)
        return res

    return _WORKER.submit(f"experiment_{exp_id}", {"experiment_id": exp_id}, runners[exp_id])


@app.get("/api/jobs/{job_id}")
def api_get_job(job_id: str) -> dict[str, Any]:
    job = _WORKER.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return job


@app.get("/api/benchmarks")
def api_get_benchmarks() -> dict[str, Any]:
    manifest = json.loads((ROOT / "data" / "benchmark" / "manifest.json").read_text(encoding="utf-8"))
    daily = json.loads((ROOT / "data" / "golden_vectors" / "imd_1948se_daily.json").read_text(encoding="utf-8"))
    transits = json.loads((ROOT / "data" / "golden_vectors" / "imd_1948se_transits.json").read_text(encoding="utf-8"))
    return {
        "manifest": manifest,
        "imd_daily_count": len(daily),
        "imd_daily_sample": daily[:60],
        "imd_transits": transits,
    }


@app.get("/api/exports/summary")
def api_get_exports() -> dict[str, Any]:
    tables_dir = ROOT / "results" / "tables"
    figures_dir = ROOT / "results" / "figures"
    tables = []
    if tables_dir.exists():
        for csv_p in sorted(tables_dir.glob("*.csv")):
            df = pd.read_csv(csv_p)
            tables.append({
                "name": csv_p.stem,
                "csv_path": f"results/tables/{csv_p.name}",
                "tex_path": f"results/tables/{csv_p.stem}.tex" if csv_p.with_suffix(".tex").is_file() else None,
                "rows": df.fillna("").to_dict(orient="records"),
                "columns": list(df.columns),
            })
    figures = []
    if figures_dir.exists():
        for png_p in sorted(figures_dir.glob("*.png")):
            figures.append({
                "name": png_p.stem,
                "png_url": f"/api/exports/file/figures/{png_p.name}",
                "svg_url": f"/api/exports/file/figures/{png_p.stem}.svg",
                "data_csv_url": f"/api/exports/file/figures/{png_p.stem}_data.csv" if (figures_dir / f"{png_p.stem}_data.csv").exists() else None,
            })
    return {"tables": tables, "figures": figures}


@app.get("/api/exports/file/{kind}/{filename}")
def api_download_export_file(kind: str, filename: str) -> FileResponse:
    if kind not in ("tables", "figures"):
        raise HTTPException(status_code=400, detail="Invalid artifact kind")
    target = (ROOT / "results" / kind / filename).resolve()
    base = (ROOT / "results" / kind).resolve()
    if not str(target).startswith(str(base)) or not target.exists():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(target)


@app.get("/api/exports/run/{run_id}/bundle")
def api_download_run_bundle(run_id: str) -> StreamingResponse:
    store = _store()
    m = store.get_run(run_id)
    if m is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    buf = io.BytesIO()
    run_dir = ROOT / "results" / "raw" / run_id
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in run_dir.rglob("*"):
            if p.is_file():
                zf.write(p, arcname=f"{run_id}/{p.name}")
        ev_csv = ROOT / "research" / "source_register" / "evidence_ledger.csv"
        if ev_csv.exists():
            zf.write(ev_csv, arcname="provenance/evidence_ledger.csv")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={run_id}_reproducibility_bundle.zip"},
    )
