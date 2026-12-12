"""Match printed solar sign ingresses to event roots by sign and chronology."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import date, timedelta

import numpy as np

from common import ROOT, experiment, write_csv, write_json
from parse_imd_1946 import DIGITS

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.events.solver import find_solar_ingresses
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd, wrap_180

PDF = "tmp/pdfs/imd_1946_sanskrit.pdf"
TRANSITS = "data/golden_vectors/imd_1948se_transits.json"
PROFILES = ("imd_pac_variable_ayanamsa_de440_v1", "modern_iau2006_consistent_v1")
TOL_DAYS = 3


def extract_1946():
    txt = subprocess.check_output(["pdftotext", "-layout", "-enc", "UTF-8", str(ROOT / PDF), "-"], encoding="utf-8").translate(DIGITS)
    blocks = re.split(r"(?=जुिलयानिदवसः\s*:\s*24\d{5}\.5\s*\n)", txt)
    matches = []
    # Identifiers are the 12 sequential printed signs, beginning at Mesha.
    for block in blocks[1:]:
        m = re.search(r"^\s*(सूयर्ः िनरयन[^\n]*?प्रिवशित[^\n]*?(\d{1,2})-(\d{2}))", block, re.M)
        if not m:
            continue
        jd = float(re.search(r"24\d{5}\.5", block).group())
        d = date(2024, 3, 21) + timedelta(days=int(jd - 2460390.5))
        if d >= date(2025, 3, 22):
            continue
        matches.append({"case_id": f"IMD-1946-{d}-solar-ingress", "gregorian_date": d.isoformat(),
                        "target_sidereal_lon_deg": 30 * len(matches), "ist_hours": int(m[2]) + int(m[3]) / 60,
                        "source_line": m[1].strip(), "source": PDF, "saka": 1946})
    assert len(matches) == 12, f"expected exactly 12 1946 source entries, found {len(matches)}"
    return matches


def main():
    inputs = [PDF, TRANSITS, *[f"data/profiles/{p}.yaml" for p in PROFILES], "data/ephemerides/de440s.bsp"]
    with experiment("M61-solar-ingress", "6.1", "What are the solar ingress residuals under each frozen profile?",
                    inputs=inputs, roles={PDF: "previously examined Saka 1946 edition; newly extracted ingress field", TRANSITS: "development reference"},
                    frozen={"profiles": PROFILES, "sign_order": "Mesha onward", "matching": "chronological, same sidereal sign; one-to-one"},
                    tolerances={"matching_days": TOL_DAYS, "printed_half_width_s": 30, "speed_central_difference_days": 0.01}):
        original = json.loads((ROOT / TRANSITS).read_text(encoding="utf-8"))
        refs = extract_1946() + [r | {"saka": 1948, "source": r["source_url"]} for r in original]
        for r in refs:
            y, m, d = map(int, r["gregorian_date"].split("-"))
            r["printed_jd_utc"] = gregorian_to_jd(y, m, d) + (r["ist_hours"] - 5.5) / 24
        reg = ProfileRegistry(ROOT / "data/profiles")
        eng = get_engine("skyfield_de440s", ROOT)
        computed, residuals, metrics = [], [], []
        for year in (1946, 1948):
            selected = sorted((r for r in refs if r["saka"] == year), key=lambda r: r["printed_jd_utc"])
            for pid in PROFILES:
                profile = reg.get(pid)
                events = find_solar_ingresses(eng, profile, selected[0]["printed_jd_utc"] - TOL_DAYS, selected[-1]["printed_jd_utc"] + TOL_DAYS)
                rows = []
                for e in events:
                    t = e.jd_ut
                    lo, hi = (eng.compute_state(profile, t + dt).sun_sidereal_lon_deg for dt in (-0.01, 0.01))
                    rows.append({"saka": year, "profile": pid, "computed_jd_utc": t, "computed_ist": e.ist_iso,
                                 "target_sidereal_lon_deg": round(e.target_deg % 360, 6),
                                 "angular_speed_arcsec_per_s": float(wrap_180(hi - lo)) / 0.02 / 24})
                computed.extend(rows)
                previous = -np.inf
                errs = []
                for r in selected:
                    t = r["printed_jd_utc"]
                    eligible = [e for e in rows if e["target_sidereal_lon_deg"] == r["target_sidereal_lon_deg"]
                                and e["computed_jd_utc"] > previous and abs(e["computed_jd_utc"] - t) <= TOL_DAYS]
                    if len(eligible) != 1:
                        residuals.append(r | {"profile": pid, "matched": False, "eligible": len(eligible)})
                        continue
                    match = eligible[0]
                    previous = match["computed_jd_utc"]
                    err = (previous - t) * 86400
                    residuals.append(r | match | {"matched": True, "eligible": 1, "residual_s": err, "outside_printing": abs(err) > 30})
                    errs.append(err)
                errors = np.asarray(errs)
                metrics.append({"saka": year, "profile": pid, "printed": len(selected), "matched": len(errors),
                                "unmatched": len(selected) - len(errors), "mae_s": np.abs(errors).mean(),
                                "bias_s": errors.mean(), "rmse_s": np.sqrt(np.mean(errors ** 2)),
                                "sample_sd_s": errors.std(ddof=1), "max_abs_s": np.abs(errors).max(initial=0),
                                "outside_30s": int((np.abs(errors) > 30).sum())})
        for name, records in (("reference_values", refs), ("computed_events", computed), ("residuals", residuals)):
            write_csv(f"modern/ingresses/{name}.csv", records)
        write_json("modern/ingresses/metrics_by_year.json", metrics)


if __name__ == "__main__":
    main()
