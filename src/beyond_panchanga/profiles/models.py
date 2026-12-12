"""Source-grounded calendar profile schemas, completeness gates, and compatibility constraints."""
from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from fractions import Fraction
from pathlib import Path
from typing import Any, Generic, TypeVar

import yaml
from pydantic import BaseModel, Field, model_validator

from beyond_panchanga.provenance.models import EvidenceStatus

T = TypeVar("T")


class ProfileType(StrEnum):
    HISTORICAL_CANDIDATE = "historical_candidate"
    HISTORICAL_AUGMENTED = "historical_augmented"
    HISTORICAL_EXTENSIBILITY = "historical_extensibility"
    MODERN_REFERENCE = "modern_reference"
    SOFTWARE_BASELINE = "software_baseline"
    SYNTHETIC = "synthetic"


class ProfileStatus(StrEnum):
    PARTIAL_UNRESOLVED = "partial_unresolved"
    COMPLETE_WITH_COMMENTARY = "complete_with_commentary"
    COMPLETE_WITH_DISPUTED_VARIANT = "complete_with_disputed_variant"
    COMPLETE = "complete"


class FactorGroup(StrEnum):
    ASTRONOMICAL_MODEL = "M_astronomical_model"
    EPOCH_AND_PARAMETERS = "EK_epoch_and_parameters"
    CORRECTION_FORMULAE = "C_correction_formulae"
    SIDEREAL_REFERENCE = "A_sidereal_reference"
    TIME_SCALE_AND_FRAME = "T_time_scale_and_frame"
    OBSERVER_AND_SUNRISE = "L_observer_and_sunrise"
    CRITICAL_INSTANT_RULE = "R_critical_instant"
    CALENDAR_ASSIGNMENT = "D_calendar_assignment"
    MONTH_AND_INTERCALATION = "N_month_and_intercalation"


class ProfileField(BaseModel, Generic[T]):
    value: T | None
    unit: str
    source_representation: str
    evidence_ids: list[str] = Field(default_factory=list)
    status: EvidenceStatus
    factor_group: FactorGroup
    notes: str = ""
    interval_bounds: tuple[float, float] | None = None
    discrete_variants: list[float | str] | None = None

    def as_fraction(self) -> Fraction | None:
        if self.value is None:
            return None
        if isinstance(self.value, int):
            return Fraction(self.value, 1)
        if isinstance(self.value, float):
            return Fraction(str(self.value))
        if isinstance(self.value, str) and "/" in self.value:
            num, den = self.value.split("/", 1)
            return Fraction(int(num.strip()), int(den.strip()))
        return None


class EpochSpec(BaseModel):
    epoch_name: str
    julian_date_epoch: ProfileField[float]
    epoch_time_of_day: ProfileField[str]  # "sunrise" or "midnight"
    reference_meridian_lon_deg: ProfileField[float]
    time_scale: ProfileField[str]  # "LMT_Lanka", "IST", "UTC", "TT"
    initial_sun_deg: ProfileField[float]
    initial_moon_deg: ProfileField[float]
    initial_moon_apogee_deg: ProfileField[float]
    initial_moon_node_deg: ProfileField[float]


class SiddhantaConstants(BaseModel):
    canonical_period_years: ProfileField[int]
    civil_days_in_period: ProfileField[int]
    sun_revolutions: ProfileField[int]
    moon_revolutions: ProfileField[int]
    moon_apogee_revolutions: ProfileField[int]
    moon_node_revolutions: ProfileField[int]


class MandaModel(BaseModel):
    correction_formula_type: ProfileField[str]  # "aryabhata_constant_epicycle", "surya_pulsating_epicycle", "de440_numerical"
    sun_apogee_deg: ProfileField[float]
    sun_apogee_rev_per_kalpa: ProfileField[int]
    sun_epicycle_even_deg: ProfileField[float]
    sun_epicycle_odd_deg: ProfileField[float]
    moon_epicycle_even_deg: ProfileField[float]
    moon_epicycle_odd_deg: ProfileField[float]
    sine_method: ProfileField[str]  # "continuous_trig", "rsine_24_table_3438"


class SiderealSpec(BaseModel):
    ayanamsa_model: ProfileField[str]  # "siddhantic_zero", "lahiri_imd_1948", "lahiri_j2000_linear"
    ayanamsa_j2000_deg: ProfileField[float]
    ayanamsa_rate_arcsec_per_year: ProfileField[float]


class ObserverSunriseSpec(BaseModel):
    sunrise_definition: ProfileField[str]  # "upper_limb_47arcmin", "upper_limb_50arcmin", "geometric_center_0deg", "siddhanta_6am_lmt"
    solar_depression_deg: ProfileField[float]
    centre_frame: ProfileField[str]  # "geocentric_apparent", "geocentric_siddhanta", "topocentric"


class CalendricalRules(BaseModel):
    civil_day_critical_instant: ProfileField[str]  # "sunrise", "midnight", "unresolved"
    tithi_span_deg: ProfileField[float]
    nakshatra_span_deg: ProfileField[float]
    yoga_span_deg: ProfileField[float]
    karana_span_deg: ProfileField[float]
    karana_sequence_rule: ProfileField[str]  # "surya_siddhanta_2_67_69", "unresolved"
    month_reckoning: ProfileField[str]  # "amanta", "purnimanta", "unresolved"
    adhika_kshaya_rule: ProfileField[str]  # "solar_ingress_count", "mean_lunar_excess", "unresolved"


class CoverageSummary(BaseModel):
    """Self-validating partition of profile field evidence statuses (F05 invariant)."""

    required_total: int
    documented: int
    inferred: int
    disputed: int
    experimental_assumption: int
    unresolved: int
    missing: int = 0
    resolved_fields: int
    evidence_coverage_ratio: float
    primary_documented_fraction: float

    @model_validator(mode="after")
    def _validate_partition(self) -> "CoverageSummary":
        accounted = (
            self.documented
            + self.inferred
            + self.disputed
            + self.experimental_assumption
            + self.unresolved
            + self.missing
        )
        if accounted != self.required_total:
            raise ValueError(
                f"Coverage status partition mismatch: sum({accounted}) != required_total({self.required_total})"
            )
        expected_resolved = self.required_total - self.unresolved - self.missing
        if self.resolved_fields != expected_resolved:
            raise ValueError(
                f"resolved_fields({self.resolved_fields}) != required_total - unresolved({expected_resolved})"
            )
        expected_cov = round(expected_resolved / self.required_total, 4) if self.required_total else 0.0
        if abs(self.evidence_coverage_ratio - expected_cov) > 1e-6:
            raise ValueError(
                f"evidence_coverage_ratio({self.evidence_coverage_ratio}) != {expected_cov}"
            )
        expected_prim = round(self.documented / self.required_total, 4) if self.required_total else 0.0
        if abs(self.primary_documented_fraction - expected_prim) > 1e-6:
            raise ValueError(
                f"primary_documented_fraction({self.primary_documented_fraction}) != {expected_prim}"
            )
        return self


class CalendarProfile(BaseModel):
    profile_id: str
    version: str
    tradition_label: str
    profile_type: ProfileType
    status: ProfileStatus
    source_bundle: list[str]
    valid_year_range: tuple[int, int]
    default_engine: str
    epoch: EpochSpec | None = None
    constants: SiddhantaConstants | None = None
    manda: MandaModel | None = None
    sidereal: SiderealSpec
    observer: ObserverSunriseSpec
    calendar_rules: CalendricalRules
    coupled_parameter_bundle_id: str
    notes: str = ""

    def iter_fields(self) -> list[tuple[str, ProfileField[Any]]]:
        fields: list[tuple[str, ProfileField[Any]]] = []
        for section_name in ("epoch", "constants", "manda", "sidereal", "observer", "calendar_rules"):
            section = getattr(self, section_name)
            if section is None:
                continue
            for fname in type(section).model_fields:
                val = getattr(section, fname)
                if isinstance(val, ProfileField):
                    fields.append((f"{section_name}.{fname}", val))
        return fields

    def completeness_summary(self) -> dict[str, Any]:
        fields = self.iter_fields()
        counts = {s.value: 0 for s in EvidenceStatus}
        unresolved_paths: list[str] = []
        missing_evidence_paths: list[str] = []
        disputed_paths: list[str] = []
        for path, pf in fields:
            counts[pf.status.value] += 1
            if pf.status == EvidenceStatus.UNRESOLVED or pf.value is None:
                unresolved_paths.append(path)
            if pf.status == EvidenceStatus.DISPUTED:
                disputed_paths.append(path)
            if pf.status != EvidenceStatus.UNRESOLVED and not pf.evidence_ids:
                missing_evidence_paths.append(path)
        total = len(fields)
        resolved = total - len(unresolved_paths)
        cov = CoverageSummary(
            required_total=total,
            documented=counts[EvidenceStatus.DOCUMENTED.value],
            inferred=counts[EvidenceStatus.INFERRED.value],
            disputed=counts[EvidenceStatus.DISPUTED.value],
            experimental_assumption=counts[EvidenceStatus.EXPERIMENTAL_ASSUMPTION.value],
            unresolved=counts[EvidenceStatus.UNRESOLVED.value],
            missing=0,
            resolved_fields=resolved,
            evidence_coverage_ratio=round(resolved / total, 4) if total else 0.0,
            primary_documented_fraction=round(counts[EvidenceStatus.DOCUMENTED.value] / total, 4) if total else 0.0,
        )
        return {
            "total_fields": cov.required_total,
            "resolved_fields": cov.resolved_fields,
            "evidence_coverage_ratio": cov.evidence_coverage_ratio,
            "primary_documented_fraction": cov.primary_documented_fraction,
            "status_counts": counts,
            "unresolved_paths": unresolved_paths,
            "disputed_paths": disputed_paths,
            "missing_evidence_paths": missing_evidence_paths,
        }

    def content_hash(self) -> str:
        raw = json.dumps(self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @model_validator(mode="after")
    def enforce_completeness_gate(self) -> "CalendarProfile":
        summary = self.completeness_summary()
        if summary["missing_evidence_paths"] and self.profile_type != ProfileType.SYNTHETIC:
            raise ValueError(
                f"Profile {self.profile_id}@{self.version} has non-unresolved fields without evidence_ids: "
                f"{summary['missing_evidence_paths']}"
            )
        if self.status in {ProfileStatus.COMPLETE, ProfileStatus.COMPLETE_WITH_COMMENTARY} and summary["unresolved_paths"]:
            raise ValueError(
                f"Profile {self.profile_id}@{self.version} cannot declare status='{self.status}' "
                f"while unresolved fields remain: {summary['unresolved_paths']}"
            )
        return self


class CompatibilityState(StrEnum):
    """What is known about a combination. Absence of evidence is `undocumented`, never `incompatible`."""

    DOCUMENTED = "documented"  # a cited source describes the combination or transition
    COMPUTATIONAL = "computational"  # executable and well defined, no claim of historical use
    UNDOCUMENTED = "undocumented"  # no source found so far
    DISPUTED = "disputed"  # sources or readings conflict
    INCOMPATIBLE = "incompatible"  # shown to be contradictory, with the reason recorded


class CompatibilityEdge(BaseModel):
    edge_id: str
    from_profile_id: str
    to_profile_id: str
    factor_group: FactorGroup
    changed_fields: list[str]
    is_admissible: bool
    state: CompatibilityState = CompatibilityState.COMPUTATIONAL
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)


class BlockedCombination(BaseModel):
    hybrid_id: str
    description: str
    violated_constraint: str
    state: CompatibilityState
    reason: str


class ProfileCompatibilityGraph(BaseModel):
    graph_version: str
    edges: list[CompatibilityEdge]
    blocked_hybrid_examples: list[BlockedCombination] = Field(default_factory=list)


def load_profile(path: Path) -> CalendarProfile:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return CalendarProfile.model_validate(data)


def load_all_profiles(profiles_dir: Path) -> dict[str, CalendarProfile]:
    registry: dict[str, CalendarProfile] = {}
    for p in sorted(profiles_dir.glob("*.yaml")):
        prof = load_profile(p)
        registry[f"{prof.profile_id}@{prof.version}"] = prof
    return registry
