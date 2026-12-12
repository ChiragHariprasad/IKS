"""Burgess, Sūrya-Siddhānta, pp. 178 and 210 (January 1, 1860)."""
from fractions import Fraction
from pathlib import Path

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry


def test_burgess_dated_solar_example():
    root = Path(__file__).resolve().parents[2]
    profile = ProfileRegistry(root / "data/profiles").get("saura_paksa_burgess_v1")
    engine = get_engine("siddhanta_exact", root)
    epoch_days = Fraction(1811945)  # Ujjayinī midnight, Burgess on I.53
    civil_days = profile.constants.civil_days_in_period.value
    apsis = engine._mean_lon_deg(
        profile.manda.sun_apogee_deg.value, profile.manda.sun_apogee_rev_per_kalpa.value,
        1000 * civil_days, epoch_days,
    )
    assert round(apsis * 3600) == 77 * 3600 + 17 * 60 + 24
    assert not profile.manda.sun_apogee_deg.discrete_variants
    assert not profile.manda.sun_apogee_deg.interval_bounds

    # The worked Washington example adds 25′06″ of mean solar motion.
    daily_motion = Fraction(360 * profile.constants.sun_revolutions.value, civil_days)
    later = epoch_days + Fraction(25 * 60 + 6, 3600) / daily_motion
    state = engine.compute_state(profile, profile.epoch.julian_date_epoch.value + float(later))
    assert round(state.sun_sidereal_lon_deg * 60) == 258 * 60 + 15


def test_exact_mean_motion_periodicity_before_float_conversion():
    root = Path(__file__).resolve().parents[2]
    profile = ProfileRegistry(root / "data/profiles").get("saura_paksa_burgess_v1")
    revolutions = profile.constants.sun_revolutions.value
    period = profile.constants.civil_days_in_period.value
    for elapsed in (Fraction(-12345, 7), Fraction(0), Fraction(54321, 13)):
        original = Fraction(revolutions, period) * elapsed
        advanced = Fraction(revolutions, period) * (elapsed + period)
        assert advanced % 1 == original % 1
