"""Evidence that does not come from this repository: IMD's Surya-siddhanta page, the 1946 almanac, Dershowitz-Reingold."""
import json
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from beyond_panchanga.astronomy import get_engine  # noqa: E402
from beyond_panchanga.profiles import ProfileRegistry  # noqa: E402
from beyond_panchanga.time.scales import gregorian_to_jd, load_benchmark_locations, wrap_180  # noqa: E402


@pytest.fixture(scope="module")
def almanac():
    return json.loads((ROOT / "data/golden_vectors/imd_1946_heldout.json").read_text(encoding="utf-8"))


def test_parsed_almanac_is_internally_consistent(almanac):
    days = almanac["daily"]
    assert len(days) == 396 and len(almanac["printed_true_ayanamsa_deg"]) == 13
    assert all(date.fromisoformat(d["gregorian_date"]).weekday() == d["vara_index"] for d in days)
    # The printed Tithi labels must advance by the number of endings printed in between.
    for a, b in zip(days, days[1:]):
        assert (b["tithi_index_at_sunrise"] - a["tithi_index_at_sunrise"]) % 30 == len(a["tithi_end_ist_hours"])


def test_saura_means_match_imd_surya_siddhanta_page():
    from validate_classical_engine import IMD_SS, IMD_SS_JD

    p, sid = ProfileRegistry(ROOT / "data/profiles").get("saura_paksa_burgess_v1"), get_engine("siddhanta_exact", ROOT)
    t = Fraction(IMD_SS_JD) - Fraction(p.epoch.julian_date_epoch.value).limit_denominator(10**9)
    days = p.constants.civil_days_in_period.value
    ours = {"sun": sid._mean_lon_deg(0.0, p.constants.sun_revolutions.value, days, t), "moon": sid._mean_lon_deg(0.0, p.constants.moon_revolutions.value, days, t),
            "sun_apogee": sid._mean_lon_deg(p.manda.sun_apogee_deg.value, 387, 1000 * days, t)}
    for key, limit in (("sun", 1.0), ("sun_apogee", 1.0), ("moon", 10.0)):
        s, d, m, x = IMD_SS[key]
        assert abs(float(wrap_180(ours[key] - (s * 30 + d + m / 60 + x / 3600)))) * 3600 < limit


def test_dershowitz_reingold_formulation_agrees():
    from validate_classical_engine import dr_longitudes

    p, sid = ProfileRegistry(ROOT / "data/profiles").get("saura_paksa_rsine_v1"), get_engine("siddhanta_exact", ROOT)
    epoch = Fraction(p.epoch.julian_date_epoch.value).limit_denominator(10**9)
    for jd in np.linspace(1903682.5, 2488069.5, 25):
        st = sid.compute_state(p, float(jd))
        sun, moon = dr_longitudes(Fraction(float(jd)).limit_denominator(10**9) - epoch, 488203)
        assert abs(float(wrap_180(st.sun_sidereal_lon_deg - sun))) < 1e-9 and abs(float(wrap_180(st.moon_sidereal_lon_deg - moon))) < 1e-9


def test_sunrise_table_needs_the_shifted_solar_position(almanac):
    from evaluate_saka1946_heldout import fewest_misses, horizon_table

    days = almanac["daily"][:365:5]
    jd0 = np.array([gregorian_to_jd(*map(int, d["gregorian_date"].split("-"))) for d in days]) - 5.5 / 24
    loc, eng = load_benchmark_locations(ROOT)["IMD_Central_Station"], get_engine("skyfield_de440s", ROOT)

    def misses(instant):
        return fewest_misses(np.concatenate([
            horizon_table(eng, jd0, loc.latitude_deg, loc.longitude_deg, sign, instant) - np.array([d[k] for d in days]) * 3600
            for sign, k in ((-1, "sunrise_ist_hours"), (1, "sunset_ist_hours"))]))

    assert misses("event + 5.5 h") == 0
    assert misses("event") > 5


def test_correct_almanac_passes_and_published_defects_fail():
    from run_fault_study import REAL, structural, Almanac
    from scipy.interpolate import CubicSpline

    class Toy:  # uniform motion is enough: the structural rules concern bookkeeping, not astronomy
        sun = staticmethod(lambda t: 0.9856 * (np.asarray(t) - 2460390.5))
        moon = staticmethod(lambda t: 13.1764 * (np.asarray(t) - 2460390.5) + 130.0)
        eot_dec = staticmethod(lambda t: (np.zeros_like(np.asarray(t, float)), np.zeros_like(np.asarray(t, float))))

    grid = np.arange(2460300.0, 2460900.0, 1.0)
    aya, jd0 = CubicSpline(grid, np.full(len(grid), 24.2)), 2460390.5 + np.arange(365)
    assert structural(Almanac(Toy, aya, jd0)).sum() == 0
    for fault in ("vara_offset", "month_modulo", "skipped_limb_missed", "karana_local_clock", "truncated_kali_day"):
        assert fault in REAL and structural(Almanac(Toy, aya, jd0, fault=fault)).any(), fault


def test_constants_equal_the_readings_of_published_specialists():
    import csv

    reg = ProfileRegistry(ROOT / "data/profiles")
    with (ROOT / "research/source_register/interpretation_reviews/scholarly_corroboration.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        assert float(dict(reg.get(r["profile_id"]).iter_fields())[r["field_path"]].value) == float(r["value"]), r


def test_arya_and_ardharatrika_match_published_tables():
    import validate_arya_external as v

    reg, sid = ProfileRegistry(ROOT / "data/profiles"), get_engine("siddhanta_exact", ROOT)
    residual = {p: np.abs(v.vakya_residuals(sid, reg.get(p))) for p in ("arya_paksa_commentary_v1", "ardharatrike_paksa_v1", "saura_paksa_burgess_v1")}
    assert residual["arya_paksa_commentary_v1"].max() < 1.2  # arcminutes; the table is printed to 1 arcminute
    assert min(residual["ardharatrike_paksa_v1"].max(), residual["saura_paksa_burgess_v1"].max()) > 2.5
    p = reg.get("ardharatrike_paksa_v1")
    for body, circumference in (("sun", 14.0), ("moon", 31.0)):
        ours = [-sid._manda_equation_deg(15.0 * j, 0.0, circumference, circumference, p.manda.correction_formula_type.value, p.manda.sine_method.value) * 60 for j in range(1, 7)]
        assert np.abs(np.array(ours) - v.KKH_EQUATIONS[body]).max() < 0.65


def test_city_bulletins_follow_the_textbook_algorithm_exactly():
    from reproduce_city_tables import EVENTS, misses, parabola_times, textbook_sun

    v = json.loads((ROOT / "data/golden_vectors/imd_1947_1948_out_of_sample.json").read_text(encoding="utf-8"))["smrs_stations"]["Delhi"]
    jd0 = np.array([gregorian_to_jd(*map(int, r["gregorian_date"].split("-"))) for r in v["rows"]]) - 5.5 / 24
    for sign, key, centres in EVENTS:
        t = parabola_times(textbook_sun, jd0, v["printed_latitude_deg"], v["printed_longitude_deg"], sign, centres)
        assert misses(t, np.array([r[key] for r in v["rows"]])) == 0
