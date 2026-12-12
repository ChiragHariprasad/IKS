import pytest

from beyond_panchanga.provenance import RunArchiveStore, RunManifest


def test_duplicate_run_preserves_archived_files(tmp_path):
    store = RunArchiveStore(tmp_path)
    manifest = RunManifest(
        run_id="original", created_at_utc="2026-12-12T00:00:00Z", profile_ids_and_hashes={},
        engine_ids_and_versions={}, code_git_commit="test", lockfile_sha256="test",
        python_version="3.12", ephemeris_manifest={}, solver_config={}, inputs_summary={},
        dataset_checksums={"fixture": "test"}, environment_metadata={"fixture": True},
    )
    store.save_run(manifest, extra_json={"result": 1})
    paths = [*sorted((store.raw_dir / "original").iterdir()), store.ledger_path]
    before = [path.read_bytes() for path in paths]
    with pytest.raises(ValueError, match="already exists"):
        store.save_run(manifest, extra_json={"result": 2})
    assert [path.read_bytes() for path in paths] == before
