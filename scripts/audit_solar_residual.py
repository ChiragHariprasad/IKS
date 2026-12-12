"""Compare positional conventions against the archived IMD Nirlon longitudes.

These diagnostic comparisons use the existing IMD-anchored sidereal offset.
They do not identify IMD's internal computation or fit a correction.
"""
import json
from pathlib import Path

import numpy as np
from skyfield.framelib import ecliptic_frame

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, wrap_180

ROOT = Path(__file__).resolve().parents[1]


def main():
    engine = get_engine("skyfield_de440s", ROOT)
    profile = ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1")
    records = json.loads((ROOT / "data/golden_vectors/imd_1947_1948_out_of_sample.json").read_text(encoding="utf-8"))["nirlon_daily_0h_tt"]
    values = {}
    for record in records:
        y, m, d = map(int, record["gregorian_date"].split("-"))
        jd = gregorian_to_jd(y, m, d)
        t = engine.ts.tt_jd(jd)
        earth = engine.earth.at(t)
        offset = ayanamsa_deg(profile, jd, scale="TT")
        for body_name, body in (("sun", engine.sun), ("moon", engine.moon)):
            astrometric = earth.observe(body)
            positions = {
                "apparent": astrometric.apparent(),
                "astrometric": astrometric,
                "geometric": body.at(t) - earth,
            }
            for convention, position in positions.items():
                _, lon, _ = position.frame_latlon(ecliptic_frame)
                residual = float(wrap_180(lon.degrees - offset - record[f"{body_name}_nirayana_deg"])) * 3600
                values.setdefault((record["saka_year"], body_name, convention), []).append(residual)
    for (year, body, convention), residuals in sorted(values.items()):
        a = np.array(residuals)
        print(f"{year} {body:4} {convention:11} n={len(a)} mean={a.mean():+.4f} arcsec rms={np.sqrt(np.mean(a*a)):.4f} arcsec")


if __name__ == "__main__":
    main()
