"""Astronomy engine interfaces and capability-alignment declarations."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from beyond_panchanga.profiles.models import CalendarProfile
from beyond_panchanga.time.scales import Location

AlignmentState = Literal["supported", "unsupported", "unknown"]


class EngineCapabilityReport(BaseModel):
    engine_id: str
    implementation_name: str
    version: str
    license: str
    independent_of_swisseph: bool
    supported_features: list[str]
    unsupported_features: list[str]
    unknown_features: list[str]


class ConfigurationAlignmentResult(BaseModel):
    profile_id: str
    engine_id: str
    is_compatible: bool
    comparison_status: Literal["aligned", "partially_aligned", "not_comparable"]
    matched_fields: list[str]
    unsupported_fields: list[str]
    unknown_fields: list[str]
    warnings: list[str]


@dataclass(frozen=True)
class SolarLunarState:
    jd_ut: float
    sun_tropical_lon_deg: float
    moon_tropical_lon_deg: float
    sun_sidereal_lon_deg: float
    moon_sidereal_lon_deg: float
    ayanamsa_deg: float
    elongation_deg: float
    yoga_sum_deg: float


class BaseAstronomyEngine(ABC):
    engine_id: str
    implementation_name: str
    version: str
    license: str
    independent_of_swisseph: bool = True

    @abstractmethod
    def capabilities(self) -> EngineCapabilityReport:
        raise NotImplementedError

    @abstractmethod
    def check_profile_alignment(self, profile: CalendarProfile) -> ConfigurationAlignmentResult:
        raise NotImplementedError

    @abstractmethod
    def compute_state(self, profile: CalendarProfile, jd_ut: float, scale: str = "UT") -> SolarLunarState:
        raise NotImplementedError

    @abstractmethod
    def solar_altitude_deg(
        self, profile: CalendarProfile, jd_ut: float, location: Location
    ) -> float:
        raise NotImplementedError
