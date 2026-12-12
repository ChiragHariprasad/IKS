"""Reproduce IMD's city sunrise and sunset tables with the algorithm of a textbook.

Montenbruck and Pfleger (Astronomy on the Personal Computer, program SUNSET) find rise and set from the sine of the
Sun's altitude at three consecutive hours, joined by a parabola, with a two-term solar theory. No parameter is fitted for
the five city bulletins. For the separate four-city table the station coordinates are found to the arcminute on the dates
that the bulletins also cover, and the remaining dates test them.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_saka1946_heldout import ROOT, eot_dec, horizon_s  # noqa: E402

from beyond_panchanga.astronomy import get_engine  # noqa: E402
from beyond_panchanga.attribution.identified_set import attribute  # noqa: E402
from beyond_panchanga.time.scales import gregorian_to_jd  # noqa: E402

TAU = 2 * np.pi
EVENTS = ((-1, "sunrise_ist_hours", (5, 7)), (1, "sunset_ist_hours", (17, 19)))


def frac(x):
    return x - np.floor(x)


def textbook_sun(jd):
    """Hour angle of the mean Sun's correction and declination from the two-term solar theory (about 1 arcminute)."""
    mjd = jd - 2400000.5
    t = (mjd - 51544.5) / 36525
    m = TAU * frac(0.993133 + 99.997361 * t)
    lon = TAU * frac(0.7859453 + m / TAU + (6191.2 * t + 6893.0 * np.sin(m) + 72.0 * np.sin(2 * m)) / 1296e3)
    x, y, z = np.cos(lon), 0.91748 * np.sin(lon), 0.39778 * np.sin(lon)
    rho = np.sqrt(1 - z * z)
    day = np.floor(mjd)
    t0 = (day - 51544.5) / 36525
    gmst = 6.697374558 + 1.0027379093 * (mjd - day) * 24 + (8640184.812866 + (0.093104 - 6.2e-6 * t0) * t0) * t0 / 3600
    return TAU * gmst / 24 - 2 * np.arctan2(y, x + rho), np.arctan2(z, rho)


def ephemeris_sun(engine):
    def sun(jd):
        eot, dec, dut = eot_dec(engine, jd)
        return TAU * (((jd - 0.5) % 1) + dut + eot - 0.5), dec
    return sun


def parabola_times(sun, jd0, lat, lon, sign, centres, dep_arcmin=50.0):
    """Rise or set in IST hours from a parabola through three hourly altitudes (search windows [4,6], [6,8], ...)."""
    def y(hour):
        ha, dec = sun(jd0 + hour / 24)
        la = np.radians(lat)
        return np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha + np.radians(lon)) + np.sin(np.radians(dep_arcmin / 60))
    best = np.full(len(jd0), np.nan)
    for c in centres:
        lo, mid, hi = y(c - 1), y(c), y(c + 1)
        a, b = (hi + lo) / 2 - mid, (hi - lo) / 2
        disc = np.sqrt(b * b - 4 * a * mid)
        for root in ((-b + disc) / (2 * a), (-b - disc) / (2 * a)):
            hit = (np.abs(root) <= 1) & np.isnan(best)
            best = np.where(hit, c + root, best)
    return best


def exact_times(engine, jd0, lat, lon, sign, hour, dep_arcmin=50.0):
    t = jd0 + hour / 24
    for _ in range(4):
        s = horizon_s(*eot_dec(engine, t), lat, lon, dep_arcmin, sign)
        t = jd0 + s / 86400
    return s / 3600


def misses(hours, printed) -> int:
    return int((np.abs((hours - printed) * 3600) > 30.0).sum())


def metro_table() -> tuple[list[date], dict[str, np.ndarray]]:
    html = (ROOT / "data/external_manifests/imd_1948se_raw/tables.html").read_text(encoding="utf-8", errors="replace")
    rows = [[re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)] for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)]
    rows = [r for r in rows if len(r) >= 19 and r[0].isdigit()]
    days = [date(2026, 3, 22) + timedelta(days=i) for i in range(len(rows))]
    assert all(int(r[2]) == d.day for r, d in zip(rows, days)), "Gregorian day column does not follow the calendar"
    hm = lambda s: int(s.split()[0]) + int(s.split()[1]) / 60
    return days, {c: np.array([[hm(r[3 + 4 * i]), hm(r[4 + 4 * i])] for r in rows]).T for i, c in enumerate(("Chennai", "Delhi", "Kolkata", "Mumbai"))}


def exact_textbook(jd0, lat, lon, sign, hour, dep_arcmin):
    """Exact crossing of the textbook Sun, by secant steps on the altitude."""
    def y(h):
        ha, dec = textbook_sun(jd0 + h / 24)
        la = np.radians(lat)
        return np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha + np.radians(lon)) + np.sin(np.radians(dep_arcmin / 60))
    a, b = np.full(len(jd0), hour - 0.3), np.full(len(jd0), hour + 0.3)
    for _ in range(8):
        ya, yb = y(a), y(b)
        step = np.where(np.abs(yb - ya) > 1e-15, yb * (b - a) / np.where(yb == ya, 1, yb - ya), 0.0)
        a, b = b, b - step
    return b


def days_to_identify(engine, stations, orders: int = 200, tau_s: float = 31.0) -> dict:
    """Identified sets over the algorithm itself: root method x solar theory x altitude. How many days single one out?"""
    factors = {"root method": ["exact", "parabola"], "solar theory": ["ephemeris", "textbook"], "altitude": ["-47'", "-50'", "-34'", "-16'", "0'"]}
    truth = {"root method": "parabola", "solar theory": "textbook", "altitude": "-50'"}
    rng, out, de = np.random.default_rng(20261213), {}, ephemeris_sun(engine)
    for city, v in stations.items():
        lat, lon, rows = v["printed_latitude_deg"], v["printed_longitude_deg"], v["rows"]
        jd0 = np.array([gregorian_to_jd(*map(int, r["gregorian_date"].split("-"))) for r in rows]) - 5.5 / 24
        ok = np.ones((2, 2, 5, len(rows)), bool)
        for sign, key, centres in EVENTS:
            printed, hour = np.array([r[key] for r in rows]), 6.3 if sign < 0 else 18.2
            for k, alt in enumerate(factors["altitude"]):
                dep = -float(alt[:-1])
                for i, j, t in ((0, 0, exact_times(engine, jd0, lat, lon, sign, hour, dep)), (0, 1, exact_textbook(jd0, lat, lon, sign, hour, dep)),
                                (1, 0, parabola_times(de, jd0, lat, lon, sign, centres, dep)), (1, 1, parabola_times(textbook_sun, jd0, lat, lon, sign, centres, dep))):
                    ok[i, j, k] &= np.abs((t - printed) * 3600) <= tau_s
        needed, wrong = {"root method": [], "all factors": []}, 0
        for _ in range(orders):
            run = np.logical_and.accumulate(ok[..., rng.permutation(len(rows))], axis=-1)
            for name in needed:
                for n in range(run.shape[-1]):
                    got = attribute(run[..., n], factors, truth)
                    wrong += sum(truth[f] != x for f, x in got.identified.items())
                    if (name in got.identified) if name != "all factors" else got.status == "identified":
                        needed[name].append(n + 1)
                        break
                else:
                    needed[name].append(len(rows) + 1)  # never singled out
        out[city] = {k: {"median_days": float(np.median(x)), "p95_days": float(np.percentile(x, 95)), "never": int(sum(n > len(rows) for n in x))} for k, x in needed.items()} | {"wrong_reports": wrong}
    return out


def main() -> None:
    engine = get_engine("skyfield_de440s", ROOT)
    stations = json.loads((ROOT / "data/golden_vectors/imd_1947_1948_out_of_sample.json").read_text(encoding="utf-8"))["smrs_stations"]
    de = ephemeris_sun(engine)
    out: dict = {"bulletins": {}, "ablation_missed": {"exact root, DE440": 0, "parabola, DE440": 0, "parabola, textbook Sun": 0}, "n": 0}
    worst_lo, worst_hi = -np.inf, np.inf
    for city, v in stations.items():
        lat, lon, rows = v["printed_latitude_deg"], v["printed_longitude_deg"], v["rows"]
        jd0 = np.array([gregorian_to_jd(*map(int, r["gregorian_date"].split("-"))) for r in rows]) - 5.5 / 24
        miss = 0
        for sign, key, centres in EVENTS:
            printed = np.array([r[key] for r in rows])
            t = parabola_times(textbook_sun, jd0, lat, lon, sign, centres)
            e = (t - printed) * 3600
            worst_lo, worst_hi = max(worst_lo, e.max() - 30), min(worst_hi, e.min() + 30)
            miss += misses(t, printed)
            out["ablation_missed"]["parabola, textbook Sun"] += misses(t, printed)
            out["ablation_missed"]["parabola, DE440"] += misses(parabola_times(de, jd0, lat, lon, sign, centres), printed)
            out["ablation_missed"]["exact root, DE440"] += misses(exact_times(engine, jd0, lat, lon, sign, 6.3 if sign < 0 else 18.2), printed)
            out["n"] += len(rows)
        out["bulletins"][city] = {"n": 2 * len(rows), "missed": miss}
    out["clock_offset_allowed_s"] = [float(worst_lo), float(worst_hi)]
    out["days_to_identify_algorithm"] = days_to_identify(engine, stations)

    days, table = metro_table()
    last = max(r["gregorian_date"] for r in stations["Delhi"]["rows"])
    new = np.array([d.isoformat() > last for d in days])
    jd0 = np.array([gregorian_to_jd(d.year, d.month, d.day) for d in days]) - 5.5 / 24
    out["separate_table"] = {"fit_until": last, "cities": {}}
    for city, printed in table.items():
        def flags(lat_min, lon_min):
            t = np.array([parabola_times(textbook_sun, jd0, lat_min / 60, lon_min / 60, s, c) for s, _, c in EVENTS])
            return np.abs((t - printed) * 3600) > 30.0
        la, lo = round(stations[city]["printed_latitude_deg"] * 60), round(stations[city]["printed_longitude_deg"] * 60)
        grid = sorted((int(flags(a, b)[:, ~new].sum()), a, b) for a in range(la - 8, la + 9) for b in range(lo - 8, lo + 9))
        seen, a, b = grid[0]
        f = flags(a, b)
        out["separate_table"]["cities"][city] = {"latitude": [a // 60, a % 60], "longitude": [b // 60, b % 60], "ties": sum(g[0] == seen for g in grid),
                                                 "fit_missed": seen, "fit_n": int(2 * (~new).sum()), "new_missed": int(f[:, new].sum()), "new_n": int(2 * new.sum()),
                                                 "contradicted": [[days[j].isoformat(), ("sunrise", "sunset")[i]] for i, j in np.argwhere(f)]}
    c = out["separate_table"]["cities"].values()
    out["separate_table"] |= {"new_missed": sum(x["new_missed"] for x in c), "new_n": sum(x["new_n"] for x in c)}
    (ROOT / "results/processed/e1_city_tables.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
