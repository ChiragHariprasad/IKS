"""Discrepancy taxonomy and report schema (Sections 6.11 and 12.3)."""
from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class DiscrepancyCategory(StrEnum):
    IMPLEMENTATION_DEFECT = "implementation_defect"
    ASTRONOMICAL_MODEL_DIFFERENCE = "model_difference"
    EPOCH_PARAMETER_DIFFERENCE = "parameter_difference"
    COORDINATE_TIME_FRAME_DIFFERENCE = "time_location_difference"
    SIDEREAL_REFERENCE_DIFFERENCE = "sidereal_reference_difference"
    OBSERVER_SUNRISE_DIFFERENCE = "observer_sunrise_difference"
    CRITICAL_TIME_ASSIGNMENT_DIFFERENCE = "convention_difference"
    MONTH_INTERCALATION_DIFFERENCE = "month_intercalation_difference"
    SOURCE_AMBIGUITY = "source_ambiguity"
    COMPOUND = "compound"
    UNRESOLVED = "unresolved"


class DiscrepancyReport(BaseModel):
    case_id: str
    run_a: str
    run_b: str
    comparison_status: Literal["aligned", "partially_aligned", "not_comparable"]
    event_type: str
    event_time_delta_seconds: float | None = None
    angular_delta_deg: float | None = None
    label_a: str | None = None
    label_b: str | None = None
    factor_differences: list[dict[str, Any]] = Field(default_factory=list)
    admissible_paths: list[dict[str, Any]] = Field(default_factory=list)
    supported_attribution: list[dict[str, Any]] = Field(default_factory=list)
    path_dependence: str | None = None
    interaction_status: Literal["none", "present", "not_identifiable", "not_tested"] = "not_tested"
    classification: list[DiscrepancyCategory] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
