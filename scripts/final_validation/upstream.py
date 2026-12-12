"""Extract and run exact upstream revisions, and present their output to the frozen verification layers."""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np
from common import CACHE, ROOT
from faultlib import ELEMENTS, strengthened_by_day, structural_by_rule

from beyond_panchanga.time.scales import gregorian_to_jd

EXT = ROOT / "tmp/external"
RUNNER = Path(__file__).with_name("upstream_runner.py")
UJJAIN, TRONDHEIM = (23.1765, 75.7885, 5.5), (63.43, 10.39, 1.0)
SAKA46 = float(gregorian_to_jd(2024, 3, 21))
# name: (station, first day, number of days). Moshier's theory starts at JD 625000.5, so the epoch itself cannot be computed.
POPULATIONS = {"ujjain_saka1946": (UJJAIN, SAKA46, 365), "trondheim_saka1946": (TRONDHEIM, SAKA46, 365), "ujjain_2961bce": (UJJAIN, 640000.5, 365)}


def extract(repo: str, rev: str) -> Path:
    dest = EXT / "versions" / f"{repo.split('/')[0]}_{rev.replace('~1', 'pre').replace('^', 'pre')}"
    if not dest.exists():
        blob = subprocess.run(["git", "-C", str(EXT / repo.replace("/", "_")), "archive", rev], capture_output=True, check=True).stdout
        dest.mkdir(parents=True)
        tarfile.open(fileobj=io.BytesIO(blob)).extractall(dest, filter="data")
    return dest


def run(repo: str, rev: str, pop: str, purnimanta=False, dlon=0.0) -> list[dict]:
    (lat, lon, tz), jd0, n = POPULATIONS[pop]
    key = CACHE / "upstream" / f"{repo.split('/')[0]}_{rev.replace('~', '-')}_{pop}_{int(purnimanta)}_{dlon:g}.jsonl"
    if not key.exists():
        tree = extract(repo, rev)
        r = subprocess.run([sys.executable, "-X", "utf8", str(RUNNER), str(tree), *map(str, (lat, lon + dlon, tz, jd0, n)), *(["purnimanta"] if purnimanta else [])], capture_output=True, text=True, encoding="utf-8", timeout=600, cwd=tree)
        if r.returncode:
            raise RuntimeError(r.stderr[-600:])
        key.parent.mkdir(parents=True, exist_ok=True)
        key.write_text(r.stdout, encoding="utf-8")
    return [json.loads(x) for x in key.read_text(encoding="utf-8").splitlines() if x.startswith("{")]


class External:
    """Duck-typed Almanac: the same attribute names as the day-level pipeline, filled with a program's printed output."""

    def __init__(self, rows: list[dict], tz: float, purnimanta=False) -> None:
        bad = lambda x: np.nan if x is None else x
        self.tz, self.cfg, self.rows = tz / 24, {"purnimanta": purnimanta}, rows
        self.jd0 = np.array([r["jd0"] for r in rows])
        self.rise, self.set = (np.array([bad(r[k]) for r in rows], float) for k in ("rise", "set"))
        self.vara = np.array([-99 if r["vara"] is None else r["vara"] for r in rows])  # 0 = Sunday here; still 0..6
        self.month = np.array([-99 if r["masa"] is None else r["masa"][0] for r in rows])
        self.adhika = np.array([bool(r["masa"] and r["masa"][1]) for r in rows])
        self.index = {k: np.array([r[k][0][0] if r[k] else -99 for r in rows]) for k in ELEMENTS}
        # An ending past the next sunrise belongs to the next day's list; a lone first ending there means "lasts all day".
        self.ends = {}
        nxt = np.append(self.rise[1:], self.rise[-1] + 1)
        for k in ELEMENTS:
            self.ends[k] = [np.array([e[1] for i, e in enumerate(r[k] or []) if e[1] is not None and (i > 0 or e[1] <= nxt[d])]) for d, r in enumerate(rows)]

    def kali_day(self, jd):
        return np.floor(np.asarray(jd) - 588465.5).astype(int)  # printed by the web application only; not an output of panchanga.py


def structural_flags(a: External) -> dict[str, np.ndarray]:
    """Structural rules whose inputs the program prints. It prints one Karana ending per day, so that rule does not apply."""
    class Local:  # the sunrise rule uses IST; give it local civil time instead
        pass
    v = Local()
    v.__dict__.update(a.__dict__)
    v.kali_day = a.kali_day
    shift = a.tz - 5.5 / 24
    v.rise, v.set = a.rise + shift, a.set + shift
    r = structural_by_rule(v)
    r.pop("karana_step_equals_endings")
    for f in r.values():
        f[-1] = False
    return r


def property_flags(a: External) -> np.ndarray:
    return np.array([bool([x for x in b if x != "kali_day:not_consecutive"]) for b in strengthened_by_day(a)])


def metamorphic_flags(a: External, east: External) -> np.ndarray:
    """MR-4 (5 degrees east is 20 min earlier) and MR-5. MR-1 to MR-3 need longitudes, which the program does not print."""
    bad = np.abs((a.rise - east.rise) * 1440 - 20) > 0.5
    bad[:-7] |= a.vara[:-7] != a.vara[7:]
    return bad


def differ(a: External, b: External, event_s: float, horizon_s: float) -> np.ndarray:
    gap = lambda x, y, tol: ~((np.abs(x - y) * 86400 <= tol) | (np.isnan(x) & np.isnan(y)))
    bad = gap(a.rise, b.rise, horizon_s) | gap(a.set, b.set, horizon_s) | (a.vara != b.vara) | (a.month != b.month) | (a.adhika != b.adhika)
    for k in ELEMENTS:
        bad |= a.index[k] != b.index[k]
        for d, (x, y) in enumerate(zip(a.ends[k], b.ends[k])):
            if k == "karana":
                x, y = x[:1], y[:1]
            bad[d] |= len(x) != len(y) or bool(len(x) and np.max(np.abs(x - y)) * 86400 > event_s)
    return bad
