"""Write the form with which an independent specialist can review the classical profiles.

The form holds every classical field, its encoded value and its source, and empty columns for the reviewer. Nothing in
it is filled in by this project: agreement statistics may be reported only after real reviewers have returned it.
"""
from __future__ import annotations

import csv
from pathlib import Path

from beyond_panchanga.profiles import ProfileRegistry

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/review_packet"
PROFILES = ("arya_paksa_strict_v1", "arya_paksa_commentary_v1", "ardharatrike_paksa_v1", "saura_paksa_burgess_v1", "saura_paksa_rsine_v1")
REVIEWER = ["reading_correct (yes/no/unsure)", "value_the_source_supports", "status_you_would_assign", "comment", "reviewer", "date"]


def main() -> None:
    with (ROOT / "research/source_register/evidence_ledger.csv").open(encoding="utf-8") as f:
        ledger = {r["assertion_id"]: r for r in csv.DictReader(f)}
    with (ROOT / "research/source_register/interpretation_reviews/scholarly_corroboration.csv").open(encoding="utf-8") as f:
        known = {(r["profile_id"].split("_")[0], r["field_path"]) for r in csv.DictReader(f)}
    OUT.mkdir(exist_ok=True)
    rows, seen = [], set()
    for pid in PROFILES:
        for path, field in ProfileRegistry(ROOT / "data/profiles").get(pid).iter_fields():
            key = (path, field.value, tuple(field.evidence_ids))
            if key in seen:  # the same reading shared by two profiles needs one judgement
                continue
            seen.add(key)
            rows.append({"item": len(rows) + 1, "profile": pid, "field": path, "encoded_value": field.value, "unit": field.unit, "wording_in_profile": field.source_representation,
                         "source": "; ".join(f"{ledger[e]['source_doc_id']} {ledger[e]['passage_locator']}" for e in field.evidence_ids if e in ledger), "status_assigned": field.status.value,
                         "published_corroboration": "yes" if (pid.split("_")[0], path) in known else "", **dict.fromkeys(REVIEWER, "")})
    # Fields without published corroboration come first: that is where a specialist's time matters most.
    rows.sort(key=lambda r: (r["published_corroboration"] == "yes", r["status_assigned"] == "documented", r["item"]))
    with (OUT / "review_form.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    open_items = sum(r["published_corroboration"] != "yes" for r in rows)
    print(f"{len(rows)} items, {open_items} without published corroboration")


if __name__ == "__main__":
    main()
