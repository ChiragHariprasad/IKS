"""Compare the anchored ayanamsa with Swiss Ephemeris's own Lahiri definition, with and without nutation.

Run: uv run --with pyswisseph python scripts/check_lahiri_definition.py
"""
import json
from pathlib import Path

import numpy as np
import swisseph as swe

from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd

ROOT = Path(__file__).resolve().parents[1]
profile = ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1")
swe.set_sid_mode(swe.SIDM_LAHIRI)
days = gregorian_to_jd(2026, 3, 22) + np.arange(365)
ours = np.array([ayanamsa_deg(profile, d, scale="TT") for d in days])
out = {
    "n_days": len(days),
    "lahiri_with_nutation_minus_anchor_arcsec": float(np.mean([swe.get_ayanamsa_ex(d, swe.FLG_MOSEPH)[1] for d in days] - ours) * 3600),
    "lahiri_without_nutation_minus_anchor_arcsec": float(np.mean([swe.get_ayanamsa(d) for d in days] - ours) * 3600),
}
(ROOT / "results/processed/e1_lahiri_definition.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(out)
