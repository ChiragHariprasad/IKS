"""Versioned immutable profile registry and compatibility graph manager."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from beyond_panchanga.profiles.models import (
    CalendarProfile,
    ProfileCompatibilityGraph,
    load_profile,
)


LEGACY_PROFILE_ALIASES = {
    "imd_modern_de440_lahiri_v1": "imd_pac_variable_ayanamsa_de440_v1",
}


class ProfileRegistry:
    def __init__(self, profiles_dir: Path) -> None:
        self.profiles_dir = profiles_dir
        self._profiles: dict[tuple[str, str], CalendarProfile] = {}
        self.graph: ProfileCompatibilityGraph | None = None
        self.reload()

    def reload(self) -> None:
        self._profiles.clear()
        for p in sorted(self.profiles_dir.glob("*.yaml")):
            if p.name == "compatibility_graph.yaml":
                data = yaml.safe_load(p.read_text(encoding="utf-8"))
                self.graph = ProfileCompatibilityGraph.model_validate(data)
                continue
            prof = load_profile(p)
            self._profiles[(prof.profile_id, prof.version)] = prof

    def list_profiles(self) -> list[CalendarProfile]:
        return list(self._profiles.values())

    def get(self, profile_id: str, version: str | None = None) -> CalendarProfile:
        resolved_id = LEGACY_PROFILE_ALIASES.get(profile_id, profile_id)
        if version is not None:
            key = (resolved_id, version)
            if key not in self._profiles:
                raise KeyError(f"Profile {profile_id}@{version} not found")
            return self._profiles[key]
        matches = [p for (pid, _), p in self._profiles.items() if pid == resolved_id]
        if not matches:
            raise KeyError(f"Profile {profile_id} not found")
        return sorted(matches, key=lambda x: x.version)[-1]

    def create_new_version(self, payload: dict[str, Any]) -> CalendarProfile:
        prof = CalendarProfile.model_validate(payload)
        key = (prof.profile_id, prof.version)
        if key in self._profiles:
            raise ValueError(
                f"Immutable profile violation: {prof.profile_id}@{prof.version} already exists. "
                "Create a new semantic version instead."
            )
        fname = f"{prof.profile_id}_v{prof.version.replace('.', '_')}.yaml"
        target = self.profiles_dir / fname
        target.write_text(
            yaml.safe_dump(prof.model_dump(mode="json"), sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        self._profiles[key] = prof
        return prof

    def check_hybrid_admissibility(
        self, profile_a_id: str, profile_b_id: str, factor_changes: list[str]
    ) -> tuple[bool, str]:
        """Verify whether substituting a subset of factor groups between A and B matches an admissible edge."""
        if self.graph is None:
            return False, "No compatibility graph loaded"
        for edge in self.graph.edges:
            if not edge.is_admissible:
                continue
            pair_ok = (
                (edge.from_profile_id == profile_a_id and edge.to_profile_id == profile_b_id)
                or (edge.to_profile_id == profile_a_id and edge.from_profile_id == profile_b_id)
            )
            if pair_ok and set(factor_changes).issubset(set(edge.changed_fields)):
                return True, edge.reason
        prof_a = self.get(profile_a_id)
        prof_b = self.get(profile_b_id)
        if prof_a.coupled_parameter_bundle_id != prof_b.coupled_parameter_bundle_id:
            return (
                False,
                f"Blocked hybrid: incompatible coupled parameter bundles "
                f"({prof_a.coupled_parameter_bundle_id} vs {prof_b.coupled_parameter_bundle_id}).",
            )
        return False, "No source-documented admissible edge covers this factor transition."
