"""Contracts are checked on valid output at both ends of every range and on one malformed value per rule."""
from datetime import date
from pathlib import Path

import pytest

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar import evaluate_civil_day
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import load_benchmark_locations
from beyond_panchanga.verification.contracts import DAY_PIPELINE, check_daily_record, check_day, check_transition

ROOT = Path(__file__).resolve().parents[2]


def day(**change):
    return {"vara": 0, "tithi": 1, "nakshatra": 1, "yoga": 1, "karana": 1, "month": 1, "adhika": False, "kali_day": 0, "civil_start": 9.77, "angles": {"elongation": 0.0},
            "sunrise": 10.0, "sunset": 10.5, "next_sunrise": 11.0, "ends": {k: [10.2, 10.8] for k in ("tithi", "nakshatra", "yoga", "karana")}} | change


def test_every_range_accepts_its_ends_and_rejects_the_neighbours():
    for name, (lo, hi) in DAY_PIPELINE.index_ranges.items():
        assert check_day(day(**{name: lo})) == check_day(day(**{name: hi})) == []
        assert check_day(day(**{name: lo - 1})) == check_day(day(**{name: hi + 1})) == [f"{name}:outside_{lo}..{hi}"]
        assert check_day(day(**{name: None})) == check_day(day(**{name: 1.0})) == [f"{name}:missing_or_not_integer"]


@pytest.mark.parametrize("change,rule", [
    ({"adhika": 1}, "adhika:not_boolean"), ({"kali_day": None}, "kali_day:missing_or_not_integer"), ({"sunrise": float("nan")}, "horizon:missing_or_not_finite"),
    ({"sunset": 9.0}, "horizon:not_in_order"), ({"civil_start": 8.9}, "horizon:sunrise_not_on_civil_day"), ({"angles": {"moon": 360.0}}, "moon:angle_outside_0..360"),
    ({"ends": {k: [10.8, 10.2] for k in ("tithi", "nakshatra", "yoga", "karana")}}, "tithi_end:not_in_order"),
    ({"ends": {k: [11.2] for k in ("tithi", "nakshatra", "yoga", "karana")}}, "yoga_end:outside_panchanga_day"), ({"ends": {}}, "karana_end:missing_or_not_finite")])
def test_malformed_values_name_the_broken_rule(change, rule):
    assert rule in check_day(day(**change))


def test_cyclic_steps_wrap_and_counters_do_not():
    a = day(vara=6, tithi=30, nakshatra=27, yoga=27, karana=60, month=12, kali_day=-1)
    b = day(vara=0, tithi=1, nakshatra=1, yoga=1, karana=2, month=1, kali_day=0)
    assert check_transition(a, b) == []
    assert check_transition(b, a | {"kali_day": 0}) == ["vara:impossible_daily_step", "tithi:impossible_daily_step", "nakshatra:impossible_daily_step",
                                                         "yoga:impossible_daily_step", "karana:impossible_daily_step", "month:impossible_daily_step", "kali_day:not_consecutive"]


def test_public_record_contract():
    rec = evaluate_civil_day(get_engine("skyfield_de440s", ROOT), ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1"),
                             date(2026, 5, 17), load_benchmark_locations(ROOT)["IMD_Central_Station"])
    assert check_daily_record(rec) == []
    e = rec.elements_at_critical_instant
    assert check_daily_record(rec.model_copy(update={"vara": "7"})) == ["vara:unknown_name"]
    assert check_daily_record(rec.model_copy(update={"elements_at_critical_instant": e.model_copy(update={"tithi_index": 0})})) == ["tithi:index_and_label_disagree", "karana:outside_tithi"]
