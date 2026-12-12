"""Compatibility-constrained discrepancy attribution over admissible profile graphs (Section 6.12)."""
from __future__ import annotations

import math
from collections import deque
from itertools import combinations
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field

from beyond_panchanga.astronomy.factory import get_engine
from beyond_panchanga.calendar.assignment import evaluate_civil_day, evaluate_instant_elements
from beyond_panchanga.events.solver import find_local_sunrise_sunset, find_tithi_boundaries
from beyond_panchanga.profiles.models import CalendarProfile, CompatibilityEdge, ProfileCompatibilityGraph
from beyond_panchanga.profiles.registry import ProfileRegistry
from beyond_panchanga.time.scales import Location, gregorian_to_jd, wrap_180
from beyond_panchanga.verification.taxonomy import DiscrepancyCategory, DiscrepancyReport


class EdgeContribution(BaseModel):
    edge_id: str
    from_profile_id: str
    to_profile_id: str
    factor_group: str
    changed_fields: list[str]
    delta_seconds: float | None = None
    label_transition: str | None = None
    reason: str
    evidence_ids: list[str]


class PathAttribution(BaseModel):
    path_profile_ids: list[str]
    edge_contributions: list[EdgeContribution]
    total_delta_seconds: float | None = None
    sum_edge_deltas_seconds: float | None = None
    additivity_residual_seconds: float | None = None


class AttributionResult(BaseModel):
    case_id: str
    profile_a_id: str
    profile_b_id: str
    event_type: str
    identifiability_status: Literal[
        "identical_configuration",
        "single_admissible_path",
        "multiple_admissible_paths",
        "joint_compound_not_identifiable",
        "unresolved_source_incomplete",
    ]
    total_delta_seconds: float | None = None
    label_a: str | None = None
    label_b: str | None = None
    factor_differences: list[dict[str, Any]] = Field(default_factory=list)
    admissible_paths: list[PathAttribution] = Field(default_factory=list)
    path_dispersion_by_factor_group: dict[str, dict[str, float]] = Field(default_factory=dict)
    interaction_status: Literal["none", "present", "not_identifiable", "not_tested"] = "not_tested"
    classifications: list[DiscrepancyCategory] = Field(default_factory=list)
    blocked_hybrids_rejected: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    explanation_summary: str


def diff_profile_factors(prof_a: CalendarProfile, prof_b: CalendarProfile) -> list[dict[str, Any]]:
    map_a = dict(prof_a.iter_fields())
    map_b = dict(prof_b.iter_fields())
    all_keys = sorted(set(map_a) | set(map_b))
    diffs: list[dict[str, Any]] = []
    for k in all_keys:
        fa = map_a.get(k)
        fb = map_b.get(k)
        va = fa.value if fa else None
        vb = fb.value if fb else None
        if va != vb:
            fg = (fa.factor_group if fa else fb.factor_group).value
            ev_ids = sorted(set((fa.evidence_ids if fa else []) + (fb.evidence_ids if fb else [])))
            diffs.append(
                {
                    "field_path": k,
                    "factor_group": fg,
                    "value_a": va,
                    "value_b": vb,
                    "status_a": fa.status.value if fa else "absent",
                    "status_b": fb.status.value if fb else "absent",
                    "evidence_ids": ev_ids,
                }
            )
    return diffs


def enumerate_admissible_paths(
    graph: ProfileCompatibilityGraph,
    start_id: str,
    target_id: str,
    max_hops: int = 5,
    shortest_only: bool = True,
) -> list[list[tuple[str, CompatibilityEdge]]]:
    """BFS simple paths over admissible transitions in G = (V, E).

    When shortest_only=True, returns minimal-hop admissible paths so single-factor transitions
    do not detour through unrelated cycles that toggle extra factors on and off.
    """
    adj: dict[str, list[tuple[str, CompatibilityEdge]]] = {}
    for e in graph.edges:
        if not e.is_admissible:
            continue
        adj.setdefault(e.from_profile_id, []).append((e.to_profile_id, e))
        rev = e.model_copy(
            update={"from_profile_id": e.to_profile_id, "to_profile_id": e.from_profile_id}
        )
        adj.setdefault(e.to_profile_id, []).append((e.from_profile_id, rev))

    paths: list[list[tuple[str, CompatibilityEdge]]] = []
    q: deque[tuple[str, list[tuple[str, CompatibilityEdge]], set[str]]] = deque(
        [(start_id, [], {start_id})]
    )
    min_len: int | None = None
    while q:
        curr, edge_seq, visited = q.popleft()
        if shortest_only and min_len is not None and len(edge_seq) > min_len:
            continue
        if curr == target_id:
            if min_len is None:
                min_len = len(edge_seq)
            if not shortest_only or len(edge_seq) == min_len:
                paths.append(edge_seq)
            continue
        if len(edge_seq) >= max_hops:
            continue
        for nxt, edge in adj.get(curr, []):
            if nxt not in visited:
                q.append((nxt, edge_seq + [(nxt, edge)], visited | {nxt}))
    return paths


def _classify_factor_groups(diffs: list[dict[str, Any]]) -> list[DiscrepancyCategory]:
    fgs = {d["factor_group"] for d in diffs}
    cats: list[DiscrepancyCategory] = []
    if "M_astronomical_model" in fgs:
        cats.append(DiscrepancyCategory.ASTRONOMICAL_MODEL_DIFFERENCE)
    if "EK_epoch_and_parameters" in fgs or "C_correction_formulae" in fgs:
        cats.append(DiscrepancyCategory.EPOCH_PARAMETER_DIFFERENCE)
    if "T_time_scale_and_frame" in fgs:
        cats.append(DiscrepancyCategory.COORDINATE_TIME_FRAME_DIFFERENCE)
    if "A_sidereal_reference" in fgs:
        cats.append(DiscrepancyCategory.SIDEREAL_REFERENCE_DIFFERENCE)
    if "L_observer_and_sunrise" in fgs:
        cats.append(DiscrepancyCategory.OBSERVER_SUNRISE_DIFFERENCE)
    if "R_critical_instant" in fgs or "D_calendar_assignment" in fgs:
        cats.append(DiscrepancyCategory.CRITICAL_TIME_ASSIGNMENT_DIFFERENCE)
    if "N_month_and_intercalation" in fgs:
        cats.append(DiscrepancyCategory.MONTH_INTERCALATION_DIFFERENCE)
    if len(cats) > 1:
        cats.append(DiscrepancyCategory.COMPOUND)
    return cats or [DiscrepancyCategory.UNRESOLVED]


def _evaluate_numeric_event(
    registry: ProfileRegistry,
    root: Path,
    profile_id: str,
    event_type: str,
    jd_anchor: float,
    location: Location,
) -> tuple[float | None, str]:
    from beyond_panchanga.time.scales import jd_to_datetime_utc

    prof = registry.get(profile_id)
    eng = get_engine(prof.default_engine, root)
    dt = jd_to_datetime_utc(jd_anchor)

    if event_type == "local_sunrise":
        rise, _ = find_local_sunrise_sunset(eng, prof, dt.year, dt.month, dt.day, location)
        return rise.jd_ut * 86400.0, rise.ist_iso
    if event_type == "tithi_boundary":
        bounds = find_tithi_boundaries(eng, prof, jd_anchor - 0.5, jd_anchor + 1.5, location.location_id)
        if bounds:
            b = min(bounds, key=lambda ev: abs(ev.jd_ut - jd_anchor))
            el = evaluate_instant_elements(eng, prof, b.jd_ut - 1e-4)
            return b.jd_ut * 86400.0, f"{el.paksha} {el.tithi_name}"
        return None, "NONE"
    # daily critical-instant categorical evaluation + critical instant timestamp
    day_rec = evaluate_civil_day(eng, prof, dt.date(), location)
    el = day_rec.elements_at_critical_instant
    lbl = f"{day_rec.lunar_month_name} | {el.paksha} {el.tithi_name} | {el.nakshatra_name}"
    return day_rec.critical_instant_jd_ut * 86400.0, lbl


def run_compatibility_attribution(
    registry: ProfileRegistry,
    root: Path,
    case_id: str,
    profile_a_id: str,
    profile_b_id: str,
    event_type: str,
    jd_anchor: float,
    location: Location,
) -> AttributionResult:
    prof_a = registry.get(profile_a_id)
    prof_b = registry.get(profile_b_id)
    diffs = diff_profile_factors(prof_a, prof_b)
    if prof_a.default_engine != prof_b.default_engine:
        diffs.append(
            {
                "field_path": "astronomical_engine",
                "factor_group": "M_astronomical_model",
                "value_a": prof_a.default_engine,
                "value_b": prof_b.default_engine,
                "status_a": "documented",
                "status_b": "documented",
                "evidence_ids": [],
            }
        )

    val_a, lbl_a = _evaluate_numeric_event(registry, root, profile_a_id, event_type, jd_anchor, location)
    val_b, lbl_b = _evaluate_numeric_event(registry, root, profile_b_id, event_type, jd_anchor, location)
    total_delta = (val_b - val_a) if (val_a is not None and val_b is not None) else None

    if profile_a_id == profile_b_id:
        return AttributionResult(
            case_id=case_id,
            profile_a_id=profile_a_id,
            profile_b_id=profile_b_id,
            event_type=event_type,
            identifiability_status="identical_configuration",
            total_delta_seconds=0.0,
            label_a=lbl_a,
            label_b=lbl_b,
            factor_differences=[],
            interaction_status="none",
            classifications=[],
            explanation_summary="Profiles are identical.",
        )

    if prof_a.completeness_summary()["unresolved_paths"] or prof_b.completeness_summary()["unresolved_paths"]:
        return AttributionResult(
            case_id=case_id,
            profile_a_id=profile_a_id,
            profile_b_id=profile_b_id,
            event_type=event_type,
            identifiability_status="unresolved_source_incomplete",
            total_delta_seconds=total_delta,
            label_a=lbl_a,
            label_b=lbl_b,
            factor_differences=diffs,
            interaction_status="not_identifiable",
            classifications=[DiscrepancyCategory.SOURCE_AMBIGUITY, DiscrepancyCategory.UNRESOLVED],
            explanation_summary="At least one profile retains unresolved primary-source fields; attribution halted cleanly.",
        )

    assert registry.graph is not None
    raw_paths = enumerate_admissible_paths(registry.graph, profile_a_id, profile_b_id)
    if not raw_paths:
        blocked_msgs = [
            f"{b.hybrid_id} [{b.state.value}]: {b.description}" for b in registry.graph.blocked_hybrid_examples
        ]
        ev_all = sorted({eid for d in diffs for eid in d.get("evidence_ids", [])})
        return AttributionResult(
            case_id=case_id,
            profile_a_id=profile_a_id,
            profile_b_id=profile_b_id,
            event_type=event_type,
            identifiability_status="joint_compound_not_identifiable",
            total_delta_seconds=total_delta,
            label_a=lbl_a,
            label_b=lbl_b,
            factor_differences=diffs,
            interaction_status="not_identifiable",
            classifications=_classify_factor_groups(diffs),
            blocked_hybrids_rejected=blocked_msgs,
            evidence_ids=ev_all,
            explanation_summary=(
                "No admissible path was found in the configured graph within the search limit. "
                "The available graph does not establish whether an unrepresented transition is incompatible."
            ),
        )

    # Evaluate each admissible path
    path_attributions: list[PathAttribution] = []
    fg_deltas: dict[str, list[float]] = {}
    all_ev: set[str] = set()
    for p_seq in raw_paths:
        p_ids = [profile_a_id] + [nid for nid, _ in p_seq]
        edge_contribs: list[EdgeContribution] = []
        running_sum = 0.0
        complete_path = True
        for idx, (nid, edge) in enumerate(p_seq):
            prev_id = p_ids[idx]
            v0, l0 = _evaluate_numeric_event(registry, root, prev_id, event_type, jd_anchor, location)
            v1, l1 = _evaluate_numeric_event(registry, root, nid, event_type, jd_anchor, location)
            d_sec = (v1 - v0) if (v0 is not None and v1 is not None) else None
            if d_sec is not None:
                running_sum += d_sec
                fg_deltas.setdefault(edge.factor_group.value, []).append(d_sec)
            else:
                complete_path = False
            all_ev.update(edge.evidence_ids)
            edge_contribs.append(
                EdgeContribution(
                    edge_id=edge.edge_id,
                    from_profile_id=prev_id,
                    to_profile_id=nid,
                    factor_group=edge.factor_group.value,
                    changed_fields=edge.changed_fields,
                    delta_seconds=d_sec,
                    label_transition=f"{l0} -> {l1}" if l0 != l1 else None,
                    reason=edge.reason,
                    evidence_ids=edge.evidence_ids,
                )
            )
        residual = (total_delta - running_sum) if total_delta is not None and complete_path else None
        path_attributions.append(
            PathAttribution(
                path_profile_ids=p_ids,
                edge_contributions=edge_contribs,
                total_delta_seconds=total_delta,
                sum_edge_deltas_seconds=running_sum if complete_path else None,
                additivity_residual_seconds=residual,
            )
        )

    dispersion = {
        fg: {"min_sec": min(vals), "max_sec": max(vals), "range_sec": max(vals) - min(vals)}
        for fg, vals in fg_deltas.items()
    }
    ident_status = "single_admissible_path" if len(path_attributions) == 1 else "multiple_admissible_paths"
    return AttributionResult(
        case_id=case_id,
        profile_a_id=profile_a_id,
        profile_b_id=profile_b_id,
        event_type=event_type,
        identifiability_status=ident_status,
        total_delta_seconds=total_delta,
        label_a=lbl_a,
        label_b=lbl_b,
        factor_differences=diffs,
        admissible_paths=path_attributions,
        path_dispersion_by_factor_group=dispersion,
        interaction_status="not_tested",
        classifications=_classify_factor_groups(diffs),
        evidence_ids=sorted(all_ev),
        explanation_summary=(
            f"Attributed via {len(path_attributions)} admissible path(s) in compatibility graph G=(V,E)."
        ),
    )


def _eval_profile_metric(
    profile: CalendarProfile,
    root: Path,
    event_type: str,
    jd_anchor: float,
    location: Location,
) -> tuple[float | None, str]:
    from beyond_panchanga.time.scales import jd_to_datetime_utc

    eng = get_engine(profile.default_engine, root)
    dt = jd_to_datetime_utc(jd_anchor)
    if event_type == "local_sunrise":
        rise, _ = find_local_sunrise_sunset(eng, profile, dt.year, dt.month, dt.day, location)
        return rise.jd_ut * 86400.0, rise.ist_iso
    if event_type == "sunrise_longitude_deg":
        rise, _ = find_local_sunrise_sunset(eng, profile, dt.year, dt.month, dt.day, location)
        el = evaluate_instant_elements(eng, profile, rise.jd_ut)
        st = eng.compute_state(profile, rise.jd_ut)
        # Numeric proxy combining arc-second solar/lunar sidereal position at sunrise + label
        return st.moon_sidereal_lon_deg * 3600.0, f"{el.tithi_name} | {el.nakshatra_name}"
    if event_type == "tithi_boundary":
        bounds = find_tithi_boundaries(eng, profile, jd_anchor - 0.5, jd_anchor + 1.5, location.location_id)
        if bounds:
            b = min(bounds, key=lambda ev: abs(ev.jd_ut - jd_anchor))
            el = evaluate_instant_elements(eng, profile, b.jd_ut - 1e-4)
            return b.jd_ut * 86400.0, f"{el.paksha} {el.tithi_name}"
        return None, "NONE"
    day_rec = evaluate_civil_day(eng, profile, dt.date(), location)
    el = day_rec.elements_at_critical_instant
    lbl = f"{day_rec.lunar_month_name} | {el.paksha} {el.tithi_name} | {el.nakshatra_name}"
    return day_rec.critical_instant_jd_ut * 86400.0, lbl


def _materialize_counterfactual_subset(
    prof_a: CalendarProfile,
    prof_b: CalendarProfile,
    active_groups: set[str],
    location_a: Location,
    location_b: Location | None = None,
) -> tuple[CalendarProfile, Location]:
    """Construct counterfactual (profile, location) flipping only admissible factor groups in active_groups."""
    p_mid = prof_a.model_copy(deep=True)
    for sec in ("manda", "sidereal", "observer", "calendar_rules"):
        sa = getattr(p_mid, sec)
        sb = getattr(prof_b, sec)
        if sa is None or sb is None:
            continue
        for fn in type(sa).model_fields:
            pf_b = getattr(sb, fn)
            if pf_b.factor_group.value in active_groups:
                setattr(sa, fn, pf_b.model_copy(deep=True))
    loc_mid = (
        location_b
        if (location_b is not None and "L_observer_and_sunrise" in active_groups)
        else location_a
    )
    return p_mid, loc_mid


def _prepare_bundle_comparison(
    prof_a: CalendarProfile,
    prof_b: CalendarProfile,
    location_a: Location,
    location_b: Location | None = None,
) -> tuple[str | None, list[str], list[dict[str, Any]]]:
    diffs = diff_profile_factors(prof_a, prof_b)
    if prof_a.default_engine != prof_b.default_engine:
        diffs.append(
            {
                "field_path": "astronomical_engine",
                "factor_group": "M_astronomical_model",
                "value_a": prof_a.default_engine,
                "value_b": prof_b.default_engine,
                "status_a": "documented",
                "status_b": "documented",
                "evidence_ids": [],
            }
        )
    if location_b is not None and (
        abs(location_a.latitude_deg - location_b.latitude_deg) > 1e-6
        or abs(location_a.longitude_deg - location_b.longitude_deg) > 1e-6
    ):
        diffs.append(
            {
                "field_path": "observer.station_coordinates",
                "factor_group": "L_observer_and_sunrise",
                "value_a": f"{location_a.location_id} ({location_a.longitude_deg:.4f}E)",
                "value_b": f"{location_b.location_id} ({location_b.longitude_deg:.4f}E)",
                "status_a": "documented",
                "status_b": "documented",
                "evidence_ids": [],
            }
        )
    identified_groups = sorted({d["factor_group"] for d in diffs})
    if prof_a.completeness_summary()["unresolved_paths"] or prof_b.completeness_summary()["unresolved_paths"]:
        return "unresolved_source_incomplete", identified_groups, diffs
    if (
        prof_a.coupled_parameter_bundle_id != prof_b.coupled_parameter_bundle_id
        or prof_a.default_engine != prof_b.default_engine
    ):
        return "joint_compound_not_identifiable", identified_groups, diffs
    return None, identified_groups, diffs


def run_heldout_bundle_attribution(
    root: Path,
    case_id: str,
    prof_a: CalendarProfile,
    prof_b: CalendarProfile,
    event_type: str,
    jd_anchor: float,
    location: Location,
    location_b: Location | None = None,
) -> dict[str, Any]:
    """Bundle-validated factorial attribution for held-out profile pairs not pre-listed in G=(V,E).

    Refuses attribution when either profile retains unresolved fields or crosses incompatible
    coupled parameter bundles; otherwise performs orthogonal single-group counterfactuals and
    measures empirical joint interaction residual epsilon_int = dY_joint - sum(dY_group).
    """
    refusal, identified_groups, _ = _prepare_bundle_comparison(prof_a, prof_b, location, location_b)
    if refusal == "unresolved_source_incomplete":
        return {
            "case_id": case_id,
            "identifiability_status": refusal,
            "identified_factor_groups": identified_groups,
            "interaction_present": False,
            "interaction_residual": 0.0,
            "abstained": True,
            "false_hybrid_created": False,
        }
    if refusal == "joint_compound_not_identifiable":
        return {
            "case_id": case_id,
            "identifiability_status": refusal,
            "identified_factor_groups": identified_groups,
            "interaction_present": False,
            "interaction_residual": None,
            "abstained": True,
            "false_hybrid_created": False,
        }

    # Within a single verified coupled bundle, isolate each changed factor group orthogonally
    v_a, l_a = _eval_profile_metric(prof_a, root, event_type, jd_anchor, location)
    v_b, l_b = _eval_profile_metric(prof_b, root, event_type, jd_anchor, location_b or location)
    if v_a is None or v_b is None:
        return {
            "case_id": case_id, "identifiability_status": "event_unavailable",
            "identified_factor_groups": identified_groups, "interaction_present": False,
            "interaction_residual": None, "abstained": True, "false_hybrid_created": False,
        }
    sum_single = 0.0
    label_flips_single = 0
    for fg in identified_groups:
        p_mid, loc_mid = _materialize_counterfactual_subset(prof_a, prof_b, {fg}, location, location_b)
        v_m, l_m = _eval_profile_metric(p_mid, root, event_type, jd_anchor, loc_mid)
        if v_m is None:
            return {
                "case_id": case_id, "identifiability_status": "event_unavailable",
                "identified_factor_groups": identified_groups, "interaction_present": False,
                "interaction_residual": None, "abstained": True, "false_hybrid_created": False,
            }
        sum_single += v_m - v_a
        if l_m != l_a:
            label_flips_single += 1

    joint_delta = (v_b - v_a) if (v_a is not None and v_b is not None) else None
    eps_int = (joint_delta - sum_single) if joint_delta is not None else 0.0
    discrete_interaction = (l_b != l_a and len(identified_groups) >= 2 and abs(eps_int) > 1e-3) or (
        l_b != l_a and label_flips_single == 0 and len(identified_groups) >= 2
    )
    return {
        "case_id": case_id,
        "identifiability_status": "bundle_validated_factorial",
        "identified_factor_groups": identified_groups,
        "joint_delta": joint_delta,
        "sum_single_deltas": sum_single,
        "interaction_residual": eps_int,
        "interaction_present": bool(abs(eps_int) > 1e-3 or discrete_interaction),
        "abstained": False,
        "label_a": l_a,
        "label_b": l_b,
        "false_hybrid_created": False,
    }


def run_exact_bundle_shapley(
    root: Path,
    case_id: str,
    prof_a: CalendarProfile,
    prof_b: CalendarProfile,
    event_type: str,
    jd_anchor: float,
    location: Location,
    location_b: Location | None = None,
) -> dict[str, Any]:
    """B5 baseline: Exact Shapley (1953) value attribution restricted strictly to admissible bundles (F09.4).

    Blocks incomplete or cross-bundle pairs with principled abstention; otherwise evaluates all 2^k
    admissible factor-group coalitions so sum(phi_g) == joint_delta exactly with zero residual.
    """
    refusal, identified_groups, _ = _prepare_bundle_comparison(prof_a, prof_b, location, location_b)
    if refusal is not None:
        return {
            "case_id": case_id,
            "identifiability_status": refusal,
            "identified_factor_groups": identified_groups,
            "shapley_values_sec": {},
            "shapley_label_flip_contrib": {},
            "joint_delta": None,
            "efficiency_residual_sec": 0.0,
            "abstained": True,
            "false_hybrid_created": False,
        }

    k = len(identified_groups)
    subset_cache: dict[frozenset[str], tuple[float, str]] = {}
    for r in range(k + 1):
        for comb in combinations(identified_groups, r):
            fs = frozenset(comb)
            p_sub, loc_sub = _materialize_counterfactual_subset(prof_a, prof_b, set(fs), location, location_b)
            val, lbl = _eval_profile_metric(p_sub, root, event_type, jd_anchor, loc_sub)
            if val is None:
                return {
                    "case_id": case_id, "identifiability_status": "event_unavailable",
                    "identified_factor_groups": identified_groups, "shapley_values_sec": {},
                    "shapley_label_flip_contrib": {}, "joint_delta": None,
                    "efficiency_residual_sec": None, "abstained": True, "false_hybrid_created": False,
                }
            subset_cache[fs] = (float(val), lbl)

    v_empty, l_empty = subset_cache[frozenset()]
    v_full, l_full = subset_cache[frozenset(identified_groups)]
    shapley_sec: dict[str, float] = {}
    shapley_lbl: dict[str, float] = {}
    fact_k = math.factorial(k) if k > 0 else 1

    for fg in identified_groups:
        others = [g for g in identified_groups if g != fg]
        phi_v = 0.0
        phi_l = 0.0
        for r in range(len(others) + 1):
            w = (math.factorial(r) * math.factorial(k - r - 1)) / fact_k
            for comb in combinations(others, r):
                s_base = frozenset(comb)
                s_with = s_base | {fg}
                v0, l0 = subset_cache[s_base]
                v1, l1 = subset_cache[s_with]
                phi_v += w * (v1 - v0)
                phi_l += w * (float(l1 != l_empty) - float(l0 != l_empty))
        shapley_sec[fg] = phi_v
        shapley_lbl[fg] = phi_l

    joint_delta = v_full - v_empty
    eff_res = joint_delta - sum(shapley_sec.values())
    return {
        "case_id": case_id,
        "identifiability_status": "bundle_safe_shapley",
        "identified_factor_groups": identified_groups,
        "shapley_values_sec": shapley_sec,
        "shapley_label_flip_contrib": shapley_lbl,
        "joint_delta": joint_delta,
        "efficiency_residual_sec": eff_res,
        "abstained": False,
        "label_a": l_empty,
        "label_b": l_full,
        "false_hybrid_created": False,
    }


def score_attribution_outcomes(outcomes: list[str]) -> dict[str, Any]:
    """4-outcome selective attribution scorer (F09.3): 'correct', 'incorrect', 'abstain', 'invalid_hybrid'."""
    n = len(outcomes)
    if n == 0:
        return {"n_cases": 0}
    n_ok = sum(1 for o in outcomes if o == "correct")
    n_wrong = sum(1 for o in outcomes if o == "incorrect")
    n_abs = sum(1 for o in outcomes if o == "abstain")
    n_inv = sum(1 for o in outcomes if o == "invalid_hybrid")
    attempted = n - n_abs
    return {
        "n_cases": n,
        "correct": n_ok,
        "incorrect": n_wrong,
        "abstain": n_abs,
        "invalid_hybrid": n_inv,
        "coverage": float(attempted / n),
        "selective_accuracy": float(n_ok / attempted) if attempted > 0 else 0.0,
        "overall_accuracy": float(n_ok / n),
        "abstain_rate": float(n_abs / n),
        "wrong_rate": float(n_wrong / n),
        "invalid_hybrid_rate": float(n_inv / n),
    }
