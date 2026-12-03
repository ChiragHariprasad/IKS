"""Compatibility-constrained discrepancy attribution over admissible profile graphs (Section 6.12)."""
from __future__ import annotations

from collections import deque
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
            f"{b['hybrid_id']}: {b['description']}" for b in registry.graph.blocked_hybrid_examples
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
                "No source-documented admissible path links these profiles; intermediate hybrids violate "
                "coupled parameter bundles or astronomical model compatibility. Reported as joint/compound difference."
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
        for idx, (nid, edge) in enumerate(p_seq):
            prev_id = p_ids[idx]
            v0, l0 = _evaluate_numeric_event(registry, root, prev_id, event_type, jd_anchor, location)
            v1, l1 = _evaluate_numeric_event(registry, root, nid, event_type, jd_anchor, location)
            d_sec = (v1 - v0) if (v0 is not None and v1 is not None) else None
            if d_sec is not None:
                running_sum += d_sec
                fg_deltas.setdefault(edge.factor_group.value, []).append(d_sec)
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
        residual = (total_delta - running_sum) if total_delta is not None else None
        path_attributions.append(
            PathAttribution(
                path_profile_ids=p_ids,
                edge_contributions=edge_contribs,
                total_delta_seconds=total_delta,
                sum_edge_deltas_seconds=running_sum,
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
        interaction_status="present" if len(raw_paths) > 1 or len(raw_paths[0]) > 1 else "none",
        classifications=_classify_factor_groups(diffs),
        evidence_ids=sorted(all_ev),
        explanation_summary=(
            f"Attributed via {len(path_attributions)} admissible path(s) in compatibility graph G=(V,E)."
        ),
    )
