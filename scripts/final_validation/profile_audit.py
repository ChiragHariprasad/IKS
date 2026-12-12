"""Audit historical profile metadata against registry fields and source IDs."""
import csv
from fractions import Fraction

from common import ROOT, experiment, write_csv

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry

LEDGER = "research/source_register/evidence_ledger.csv"
PRIOR = "research/source_register/profile_completeness.csv"


def main():
    inputs = [LEDGER, PRIOR] + [p.relative_to(ROOT).as_posix() for p in (ROOT / "data/profiles").glob("*.yaml")]
    with experiment("C36-profile-audit", "3.6", "Are the declared registry evidence statuses internally consistent?",
                    inputs=inputs, frozen={"profiles": "all current registry entries", "apsis_trajectory_days": [0, 1811945, 1871948]},
                    hypotheses=["stale mean-only solar mandocca evidence status"], tolerances={"apsis_deg": 1e-12}):
        reg = ProfileRegistry(ROOT / "data/profiles")
        eng = get_engine("siddhanta_exact", ROOT)
        with (ROOT / LEDGER).open(encoding="utf-8", newline="") as f:
            sources = {r["assertion_id"]: r for r in csv.DictReader(f)}
        with (ROOT / PRIOR).open(encoding="utf-8", newline="") as f:
            old = {r["profile_id"]: r for r in csv.DictReader(f)}
        counts, disputes, relationships, apsides = [], [], [], []
        for p in reg.list_profiles():
            c = p.completeness_summary()
            counts.append({"profile_id": p.profile_id, "declared_status": p.status.value, "fields": c["total_fields"],
                           **c["status_counts"], "old_disputed_count": old.get(p.profile_id, {}).get("disputed_count"),
                           "coverage": c["evidence_coverage_ratio"],
                           "dispute_status_without_disputed_field": p.status.value == "complete_with_disputed_variant" and not c["disputed_paths"]})
            for path, field in p.iter_fields():
                if field.status.value == "disputed" or (p.profile_id == "saura_paksa_mean_only_v1" and path == "manda.sun_apogee_deg"):
                    disputes.append({"profile_id": p.profile_id, "field": path, "evidence_status": field.status.value,
                                     "value": field.value, "known_stale_field_corrected": p.profile_id == "saura_paksa_mean_only_v1"})
                for evidence_id in field.evidence_ids:
                    source = sources.get(evidence_id)
                    relationships.append({"profile_id": p.profile_id, "field": path, "evidence_id": evidence_id,
                                          "declared_field_status": field.status.value, "ledger_entry_exists": source is not None,
                                          "ledger_source": source.get("source_doc_id") if source else None,
                                          "ledger_status": source.get("status") if source else None})
            if not p.profile_id.startswith("saura_"):
                continue
            days = p.constants.civil_days_in_period.value * 1000
            value = p.manda.sun_apogee_deg.value
            rate = p.manda.sun_apogee_rev_per_kalpa.value
            for elapsed in (0, 1811945, 1871948):
                expected = float((Fraction(7713, 100) + Fraction(360 * 387 * elapsed, days)) % 360)
                actual = eng._mean_lon_deg(value, rate, days, Fraction(elapsed))
                apsides.append({"profile_id": p.profile_id, "epoch_jd": p.epoch.julian_date_epoch.value,
                               "epoch_value_deg": value, "revolutions_per_kalpa": rate, "elapsed_days": elapsed,
                               "expected_deg": expected, "actual_deg": actual, "abs_difference_deg": abs(actual - expected)})
        for name, rows in (("profile_partition_counts", counts), ("disputed_fields", disputes),
                           ("source_ledger_consistency", relationships), ("mandocca_regression_results", apsides)):
            write_csv(f"classical/profile_audit/{name}.csv", rows)
        assert len(counts) == 13 and all(abs(r["abs_difference_deg"]) <= 1e-12 for r in apsides)


if __name__ == "__main__":
    main()
