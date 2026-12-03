"""Calendrical assignment layer: strictly decoupled from astronomical event solving."""
from __future__ import annotations

import math
from datetime import date
from typing import Literal

from pydantic import BaseModel

from beyond_panchanga.astronomy.base import BaseAstronomyEngine
from beyond_panchanga.events.solver import (
    EventRecord,
    find_conjunctions,
    find_local_sunrise_sunset,
    find_nakshatra_boundaries,
    find_solar_ingresses,
    find_tithi_boundaries,
    find_yoga_boundaries,
)
from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.provenance.models import EvidenceStatus
from beyond_panchanga.time.scales import Location, gregorian_to_jd, jd_to_ist_iso

TITHI_NAMES = (
    "Pratipad", "Dvitīyā", "Tṛtīyā", "Caturthī", "Pañcamī",
    "Ṣaṣṭhī", "Saptamī", "Aṣṭamī", "Navamī", "Daśamī",
    "Ekādaśī", "Dvādaśī", "Trayodaśī", "Caturdaśī", "Pūrṇimā",
)

NAKSHATRA_NAMES = (
    "Aśvinī", "Bharaṇī", "Kṛttikā", "Rohiṇī", "Mṛgaśiras", "Ārdrā", "Punarvasu",
    "Puṣya", "Āśleṣā", "Maghā", "Pūrva Phalgunī", "Uttara Phalgunī", "Hasta", "Citrā",
    "Svātī", "Viśākhā", "Anurādhā", "Jyeṣṭhā", "Mūla", "Pūrva Āṣāḍhā", "Uttara Āṣāḍhā",
    "Śravaṇa", "Dhaniṣṭhā", "Śatabhiṣaj", "Pūrva Bhādrapadā", "Uttara Bhādrapadā", "Revatī",
)

YOGA_NAMES = (
    "Viṣkumbha", "Prīti", "Āyuṣmān", "Saubhāgya", "Śobhana", "Atigaṇḍa", "Sukarmā",
    "Dhṛti", "Śūla", "Gaṇḍa", "Vṛddhi", "Dhruva", "Vyāghāta", "Harṣaṇa",
    "Vajra", "Siddhi", "Vyatīpāta", "Varīyān", "Parigha", "Śiva", "Siddha",
    "Sādhya", "Śubha", "Śukla", "Brahma", "Indra", "Vaidhṛti",
)

MOVABLE_KARANAS = ("Bava", "Bālava", "Kaulava", "Taitila", "Gara", "Vaṇij", "Viṣṭi")
VARA_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
RASI_NAMES = (
    "Meṣa", "Vṛṣabha", "Mithuna", "Karkaṭa", "Siṃha", "Kanyā",
    "Tulā", "Vṛścika", "Dhanus", "Makara", "Kumbha", "Mīna",
)
LUNAR_MONTH_NAMES = (
    "Caitra", "Vaiśākha", "Jyeṣṭha", "Āṣāḍha", "Śrāvaṇa", "Bhādrapada",
    "Āśvina", "Kārttika", "Mārgaśīrṣa", "Pauṣa", "Māgha", "Phālguna",
)


def tithi_label_from_index(idx: int) -> tuple[str, str]:
    paksha = "Śukla" if idx <= 15 else "Kṛṣṇa"
    if idx == 30:
        return paksha, "Amāvāsyā"
    if idx == 15:
        return paksha, "Pūrṇimā"
    sub = ((idx - 1) % 15)
    return paksha, TITHI_NAMES[sub]


def karana_name_from_slot(slot: int, rule: str | None) -> str:
    """Explicit SS 2.67-69 slot-to-name mapping (never inferred from arithmetic alone)."""
    if rule != "surya_siddhanta_2_67_69":
        return "UNRESOLVED"
    if slot == 1:
        return "Kiṃstughna"
    if 2 <= slot <= 57:
        return MOVABLE_KARANAS[(slot - 2) % 7]
    if slot == 58:
        return "Śakuni"
    if slot == 59:
        return "Catuṣpada"
    if slot == 60:
        return "Nāga"
    raise ValueError(f"Invalid karana slot: {slot}")


class InstantElements(BaseModel):
    jd_ut: float
    ist_iso: str
    sun_sidereal_lon_deg: float
    moon_sidereal_lon_deg: float
    elongation_deg: float
    tithi_index: int
    tithi_name: str
    paksha: str
    nakshatra_index: int | None
    nakshatra_name: str
    nakshatra_pada: int | None
    yoga_index: int | None
    yoga_name: str
    karana_slot: int | None
    karana_name: str
    sun_rasi: str
    moon_rasi: str


class DailyPanchangaRecord(BaseModel):
    gregorian_date: str
    profile_id: str
    profile_version: str
    engine_id: str
    location_id: str
    critical_instant_type: str
    critical_instant_jd_ut: float
    critical_instant_ist_iso: str
    sunrise_jd_ut: float | None = None
    sunrise_ist_iso: str | None = None
    sunset_jd_ut: float | None = None
    vara: str
    elements_at_critical_instant: InstantElements
    tithi_transitions_in_day: list[EventRecord] = []
    nakshatra_transitions_in_day: list[EventRecord] = []
    yoga_transitions_in_day: list[EventRecord] = []
    lunar_month_name: str
    lunar_month_status: Literal["shuddha", "adhika", "kshaya_adjacent", "unresolved"]
    month_reckoning: str


def evaluate_instant_elements(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_ut: float,
) -> InstantElements:
    st = engine.compute_state(profile, jd_ut)
    tithi_span = float(profile.calendar_rules.tithi_span_deg.value or 12.0)
    tithi_idx = min(30, 1 + int(math.floor(st.elongation_deg / tithi_span)))
    paksha, t_name = tithi_label_from_index(tithi_idx)

    if profile.calendar_rules.nakshatra_span_deg.status == EvidenceStatus.UNRESOLVED:
        nak_idx, nak_name, pada = None, "UNRESOLVED", None
    else:
        n_span = float(profile.calendar_rules.nakshatra_span_deg.value or (360.0 / 27.0))
        nak_idx = min(27, 1 + int(math.floor(st.moon_sidereal_lon_deg / n_span)))
        nak_name = NAKSHATRA_NAMES[nak_idx - 1]
        pada = min(4, 1 + int(math.floor((st.moon_sidereal_lon_deg % n_span) / (n_span / 4.0))))

    if profile.calendar_rules.yoga_span_deg.status == EvidenceStatus.UNRESOLVED:
        yoga_idx, yoga_name = None, "UNRESOLVED"
    else:
        y_span = float(profile.calendar_rules.yoga_span_deg.value or (360.0 / 27.0))
        yoga_idx = min(27, 1 + int(math.floor(st.yoga_sum_deg / y_span)))
        yoga_name = YOGA_NAMES[yoga_idx - 1]

    if profile.calendar_rules.karana_sequence_rule.status == EvidenceStatus.UNRESOLVED:
        kar_slot, kar_name = None, "UNRESOLVED"
    else:
        k_span = float(profile.calendar_rules.karana_span_deg.value or 6.0)
        kar_slot = min(60, 1 + int(math.floor(st.elongation_deg / k_span)))
        kar_name = karana_name_from_slot(kar_slot, profile.calendar_rules.karana_sequence_rule.value)

    sun_rasi = RASI_NAMES[min(11, int(math.floor(st.sun_sidereal_lon_deg / 30.0)))]
    moon_rasi = RASI_NAMES[min(11, int(math.floor(st.moon_sidereal_lon_deg / 30.0)))]

    return InstantElements(
        jd_ut=jd_ut,
        ist_iso=jd_to_ist_iso(jd_ut),
        sun_sidereal_lon_deg=st.sun_sidereal_lon_deg,
        moon_sidereal_lon_deg=st.moon_sidereal_lon_deg,
        elongation_deg=st.elongation_deg,
        tithi_index=tithi_idx,
        tithi_name=t_name,
        paksha=paksha,
        nakshatra_index=nak_idx,
        nakshatra_name=nak_name,
        nakshatra_pada=pada,
        yoga_index=yoga_idx,
        yoga_name=yoga_name,
        karana_slot=kar_slot,
        karana_name=kar_name,
        sun_rasi=sun_rasi,
        moon_rasi=moon_rasi,
    )


def determine_lunar_month(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    jd_ut: float,
    precomputed_conjunctions: list[EventRecord] | None = None,
    precomputed_ingresses: list[EventRecord] | None = None,
) -> tuple[str, Literal["shuddha", "adhika", "kshaya_adjacent", "unresolved"]]:
    if profile.calendar_rules.month_reckoning.status == EvidenceStatus.UNRESOLVED:
        return "UNRESOLVED", "unresolved"
    # Find enclosing new-moon conjunctions around jd_ut (within +/- 35 days)
    conjs = (
        precomputed_conjunctions
        if precomputed_conjunctions is not None
        else find_conjunctions(engine, profile, jd_ut - 35.0, jd_ut + 35.0)
    )
    prev_conjs = [c for c in conjs if c.jd_ut <= jd_ut]
    next_conjs = [c for c in conjs if c.jd_ut > jd_ut]
    if not prev_conjs or not next_conjs:
        return "UNRESOLVED", "unresolved"
    t_new_prev = prev_conjs[-1].jd_ut
    t_new_next = next_conjs[0].jd_ut

    ingresses = (
        [ing for ing in precomputed_ingresses if t_new_prev <= ing.jd_ut <= t_new_next]
        if precomputed_ingresses is not None
        else find_solar_ingresses(engine, profile, t_new_prev, t_new_next)
    )
    q_j = len(ingresses)
    st_end = engine.compute_state(profile, t_new_next)
    # Standard Amanta naming (verified against IMD 1948 SE):
    # Month containing Mesha (0) ingress is Caitra (0); Vrisha (1) -> Vaisakha (1); Mithuna (2) -> Jyeshtha (2).
    if q_j == 0:
        sun_rasi_idx = int(math.floor(st_end.sun_sidereal_lon_deg / 30.0)) % 12
        m_idx = (sun_rasi_idx + 1) % 12
        status: Literal["shuddha", "adhika", "kshaya_adjacent", "unresolved"] = "adhika"
    elif q_j == 1:
        ing_rasi_idx = int(round(ingresses[0].target_deg / 30.0)) % 12
        m_idx = ing_rasi_idx % 12
        status = "shuddha"
    else:
        ing_rasi_idx = int(round(ingresses[0].target_deg / 30.0)) % 12
        m_idx = ing_rasi_idx % 12
        status = "kshaya_adjacent"

    # Purnimanta shifts Krishna Paksha (tithi 16..30) to the next named month
    if profile.calendar_rules.month_reckoning.value == "purnimanta":
        st_now = engine.compute_state(profile, jd_ut)
        if st_now.elongation_deg >= 180.0:
            m_idx = (m_idx + 1) % 12

    return LUNAR_MONTH_NAMES[m_idx], status


def evaluate_civil_day(
    engine: BaseAstronomyEngine,
    profile: CalendarProfile,
    greg_date: date,
    location: Location,
    precomputed_conjunctions: list[EventRecord] | None = None,
    precomputed_ingresses: list[EventRecord] | None = None,
) -> DailyPanchangaRecord:
    y, m, d = greg_date.year, greg_date.month, greg_date.day
    crit_rule = str(profile.calendar_rules.civil_day_critical_instant.value)
    sunrise_ev, sunset_ev = find_local_sunrise_sunset(engine, profile, y, m, d, location)
    next_sunrise_ev, _ = find_local_sunrise_sunset(
        engine, profile, *(_next_ymd(y, m, d)), location, include_sunset=False
    )

    if crit_rule == "midnight":
        crit_jd = gregorian_to_jd(y, m, float(d)) - location.utc_offset_hours / 24.0
        day_end_jd = crit_jd + 1.0
    else:
        crit_jd = sunrise_ev.jd_ut
        day_end_jd = next_sunrise_ev.jd_ut

    elements = evaluate_instant_elements(engine, profile, crit_jd)
    t_bounds = find_tithi_boundaries(engine, profile, crit_jd, day_end_jd, location.location_id)
    n_bounds = find_nakshatra_boundaries(engine, profile, crit_jd, day_end_jd, location.location_id)
    y_bounds = find_yoga_boundaries(engine, profile, crit_jd, day_end_jd, location.location_id)

    for ev in t_bounds:
        if ev.sector_index:
            pk, nm = tithi_label_from_index(ev.sector_index)
            ev.sector_name = f"{pk} {nm}"
    for ev in n_bounds:
        if ev.sector_index:
            ev.sector_name = NAKSHATRA_NAMES[ev.sector_index - 1]
    for ev in y_bounds:
        if ev.sector_index:
            ev.sector_name = YOGA_NAMES[ev.sector_index - 1]

    m_name, m_status = determine_lunar_month(
        engine, profile, crit_jd,
        precomputed_conjunctions=precomputed_conjunctions,
        precomputed_ingresses=precomputed_ingresses,
    )
    return DailyPanchangaRecord(
        gregorian_date=greg_date.isoformat(),
        profile_id=profile.profile_id,
        profile_version=profile.version,
        engine_id=engine.engine_id,
        location_id=location.location_id,
        critical_instant_type=crit_rule,
        critical_instant_jd_ut=crit_jd,
        critical_instant_ist_iso=jd_to_ist_iso(crit_jd),
        sunrise_jd_ut=sunrise_ev.jd_ut,
        sunrise_ist_iso=sunrise_ev.ist_iso,
        sunset_jd_ut=sunset_ev.jd_ut if sunset_ev else None,
        vara=VARA_NAMES[greg_date.weekday()],
        elements_at_critical_instant=elements,
        tithi_transitions_in_day=t_bounds,
        nakshatra_transitions_in_day=n_bounds,
        yoga_transitions_in_day=y_bounds,
        lunar_month_name=m_name,
        lunar_month_status=m_status,
        month_reckoning=str(profile.calendar_rules.month_reckoning.value or "UNRESOLVED"),
    )


def _next_ymd(y: int, m: int, d: int) -> tuple[int, int, int]:
    from datetime import timedelta
    nd = date(y, m, d) + timedelta(days=1)
    return nd.year, nd.month, nd.day
