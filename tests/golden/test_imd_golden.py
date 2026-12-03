import json
from datetime import date
from pathlib import Path

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar import evaluate_civil_day
from beyond_panchanga.events import find_solar_ingresses
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations

ROOT = Path(__file__).resolve().parents[2]


def test_imd_1948se_anchor_days_and_adhika_month():
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    locs = load_benchmark_locations(ROOT)
    central = locs["IMD_Central_Station"]
    de440 = get_engine("skyfield_de440s", ROOT)
    imd_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")

    daily_golden = {
        r["gregorian_date"]: r
        for r in json.loads((ROOT / "data/golden_vectors/imd_1948se_daily.json").read_text(encoding="utf-8"))
    }

    # Day 1 Chaitra: 2026-03-22
    r1 = evaluate_civil_day(de440, imd_prof, date(2026, 3, 22), central)
    assert r1.lunar_month_name == "Caitra"
    assert r1.lunar_month_status == "shuddha"
    assert r1.elements_at_critical_instant.tithi_name == "Caturthī"
    g1 = daily_golden["2026-03-22"]
    jd_0h_ist = gregorian_to_jd(2026, 3, 22.0) - 5.5 / 24.0
    tithi_end_ist_h = (r1.tithi_transitions_in_day[0].jd_ut - jd_0h_ist) * 24.0
    assert abs(tithi_end_ist_h - g1["tithi_end_ist_hours"]) * 60.0 < 1.0

    # Adhika Jyaishtha (Mala Jyaishtha): 2026-05-17
    r_adh = evaluate_civil_day(de440, imd_prof, date(2026, 5, 17), central)
    assert r_adh.lunar_month_name == "Jyeṣṭha"
    assert r_adh.lunar_month_status == "adhika"
    assert r_adh.elements_at_critical_instant.tithi_name == "Pratipad"

    # Mesha Sankranti: 2026-04-14 09:33 IST
    ings = find_solar_ingresses(
        de440, imd_prof, gregorian_to_jd(2026, 4, 13.0), gregorian_to_jd(2026, 4, 15.0)
    )
    assert len(ings) == 1
    assert ings[0].target_deg == 0.0
    jd_apr14_0h_ist = gregorian_to_jd(2026, 4, 14.0) - 5.5 / 24.0
    mesha_ist_h = (ings[0].jd_ut - jd_apr14_0h_ist) * 24.0
    assert abs(mesha_ist_h - (9.0 + 33.0 / 60.0)) * 60.0 < 1.0

    # Verify 1-arcsec 00:00 TT Nirayana longitudes match under True Chitrapaksha J2000
    lons = json.loads((ROOT / "data/golden_vectors/imd_1948se_longitudes.json").read_text(encoding="utf-8"))
    assert len(lons) == 365
    from beyond_panchanga.time import wrap_180
    st0 = de440.compute_state(imd_prof, gregorian_to_jd(2026, 3, 22.0), scale="TT")
    assert abs(float(wrap_180(st0.sun_sidereal_lon_deg - lons[0]["sun_nirayana_deg"]))) * 3600.0 < 1.0
    assert abs(float(wrap_180(st0.moon_sidereal_lon_deg - lons[0]["moon_nirayana_deg"]))) * 3600.0 < 1.0
