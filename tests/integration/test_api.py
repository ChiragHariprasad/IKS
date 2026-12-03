from pathlib import Path
import shutil
import sqlite3

from fastapi.testclient import TestClient

from beyond_panchanga.api import app

client = TestClient(app)


def test_api_core_endpoints():
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_overview = client.get("/api/overview")
    assert r_overview.status_code == 200
    ov = r_overview.json()
    assert ov["health"]["total_profiles"] >= 11
    assert "experiments_summary" in ov

    r_prof = client.get("/api/profiles")
    assert r_prof.status_code == 200
    assert len(r_prof.json()) >= 11

    r_sources = client.get("/api/sources")
    assert r_sources.status_code == 200
    assert len(r_sources.json()["evidence_assertions"]) >= 20

    r_eng = client.get("/api/engines")
    assert r_eng.status_code == 200
    assert len(r_eng.json()["internal_engines"]) == 3

    r_graph = client.get("/api/compatibility-graph")
    assert r_graph.status_code == 200
    assert len(r_graph.json()["edges"]) >= 8

    r_val = client.post(
        "/api/reconstruction/validate",
        json={
            "profile_a_id": "saura_paksa_burgess_v1",
            "engine_a_id": "skyfield_de440s",
            "profile_b_id": "imd_pac_variable_ayanamsa_de440_v1",
            "engine_b_id": "skyfield_de440s",
        },
    )
    assert r_val.status_code == 200
    assert r_val.json()["both_executable"] is False

    r_attr = client.post(
        "/api/attribution/runs",
        json={
            "profile_a_id": "arya_paksa_commentary_v1",
            "profile_b_id": "saura_paksa_burgess_v1",
            "event_type": "tithi_boundary",
            "date_iso": "2026-03-22",
            "location_id": "IMD_Central_Station",
        },
    )
    assert r_attr.status_code == 200
    assert r_attr.json()["identifiability_status"] == "single_admissible_path"

    r_unc = client.post(
        "/api/uncertainty/runs",
        json={
            "profile_id": "imd_pac_variable_ayanamsa_de440_v1",
            "date_iso": "2026-03-22",
            "location_id": "IMD_Central_Station",
            "coord_sigma_arcmin": 1.0,
            "perturbation_seconds": 60.0,
        },
    )
    assert r_unc.status_code == 200
    unc = r_unc.json()
    assert len(unc["tolerance_sweeps"]) >= 3
    assert unc["gum_location_sensitivity"]["half_width_seconds"] > 2.0
    assert unc["gum_location_sensitivity"]["jacobian_lon_sec_per_arcmin"] < -3.5

    r_ver = client.get("/api/verification/summary")
    assert r_ver.status_code == 200
    ver = r_ver.json()
    assert len(ver["fault_catalog"]) == 13
    assert all(bool(m["passed"]) for m in ver["live_metamorphic_checks"])

    r_exp = client.get("/api/experiments")
    assert r_exp.status_code == 200
    assert len(r_exp.json()["summary"]) == 7

    r_exports = client.get("/api/exports/summary")
    assert r_exports.status_code == 200
    exp_sum = r_exports.json()
    assert len(exp_sum["tables"]) == 12
    assert len(exp_sum["figures"]) == 10

    # Smoke-test POST /api/runs and clean up synthetic run record to preserve canonical archive
    root = Path(__file__).resolve().parents[2]
    ledger_path = root / "results" / "raw" / "archive_ledger.jsonl"
    ledger_before = ledger_path.read_text(encoding="utf-8") if ledger_path.exists() else None
    r_run = client.post(
        "/api/runs",
        json={
            "profile_a_id": "imd_pac_variable_ayanamsa_de440_v1",
            "engine_a_id": "astronomy_engine_vsop",
            "profile_b_id": "modern_de440_generic_0833_v1",
            "engine_b_id": "astronomy_engine_vsop",
            "date_iso": "2026-03-22",
            "location_id": "IMD_Central_Station",
            "ist_hour": 12.0,
        },
    )
    assert r_run.status_code == 200
    run_id = r_run.json()["manifest"]["run_id"]
    assert run_id.startswith("RUN-")
    assert "day_a" in r_run.json()["summary"]
    run_dir = root / "results" / "raw" / run_id
    if run_dir.exists():
        shutil.rmtree(run_dir)
    with sqlite3.connect(root / "results" / "raw" / "runs.sqlite") as conn:
        conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
        conn.commit()
    if ledger_before is not None:
        ledger_path.write_text(ledger_before, encoding="utf-8")
