"""Factory for pluggable astronomy engine instances."""
from __future__ import annotations

from pathlib import Path

from beyond_panchanga.astronomy.astro_engine import AstronomyEngineAdapter
from beyond_panchanga.astronomy.base import BaseAstronomyEngine
from beyond_panchanga.astronomy.de440 import SkyfieldDE440Engine
from beyond_panchanga.astronomy.siddhanta import SiddhantaExactEngine


def get_engine(engine_id: str, root: Path) -> BaseAstronomyEngine:
    if engine_id == "siddhanta_exact":
        return SiddhantaExactEngine()
    if engine_id == "skyfield_de440s":
        return SkyfieldDE440Engine(root)
    if engine_id == "astronomy_engine_vsop":
        return AstronomyEngineAdapter()
    raise KeyError(f"Unknown engine_id: {engine_id}")


def list_engines(root: Path) -> list[BaseAstronomyEngine]:
    return [
        SiddhantaExactEngine(),
        SkyfieldDE440Engine(root),
        AstronomyEngineAdapter(),
    ]
