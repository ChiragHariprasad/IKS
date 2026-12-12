"""Runs inside one extracted revision of drik-panchanga: python -I upstream_runner.py TREE LAT LON TZ JD0 NDAYS [purnimanta]

Prints one JSON object per civil day. Calls the program's own functions only; a failure is recorded, not repaired.
Old revisions need legacy pyswisseph signatures; `shim` restores those and changes no astronomy.
"""
import inspect
import json
import sys

tree, lat, lon, tz, jd0, n = sys.argv[1], *map(float, sys.argv[2:6]), int(sys.argv[6])
purn = len(sys.argv) > 7 and sys.argv[7] == "purnimanta"
sys.path.insert(0, tree)
import swisseph as swe  # noqa: E402

shimmed = False
src = open(tree + "/panchanga.py", encoding="utf-8").read()
if "geopos" not in src:  # 2013-2014 revisions
    shimmed = True
    _rt, _cu = swe.rise_trans, swe.calc_ut
    swe.rise_trans = lambda jd, body, lon, lat, rsmi=0, **k: _rt(jd, body, rsmi=rsmi, geopos=(lon, lat, 0.0))
    swe.calc_ut = lambda jd, body, flag=0, **k: _cu(jd, body, flag)[0]
import panchanga as p  # noqa: E402

place = p.Place(lat, lon, tz)
for f, a in (("set_chosen_ayanamsa", "citra"), ("set_nakshatra_system", "equal")):
    if hasattr(p, f):
        getattr(p, f)(a)


def ut(v, jd):  # an old-style [h, m, s] counts from local midnight of jd; a float is already a UT Julian Date
    return jd + (v[0] + v[1] / 60 + v[2] / 3600 - tz) / 24 if isinstance(v, (list, tuple)) else float(v)


def horizon(f, jd):
    r = f(jd, place)
    if isinstance(r, (list, tuple)):
        return r[0] - tz / 24 if len(r) == 2 else ut(r, jd)
    return float(r)


for k in range(n):
    jd, rec, err = jd0 + k, {"jd0": jd0 + k}, {}

    def put(name, fn):
        try:
            rec[name] = fn()
        except Exception as e:  # recorded as a missing output
            rec[name], err[name] = None, f"{type(e).__name__}: {e}"[:200]
    put("rise", lambda: horizon(p.sunrise, jd))
    put("set", lambda: horizon(p.sunset, jd))
    put("vara", lambda: p.vaara(jd))
    for kind in ("tithi", "nakshatra", "yoga", "karana"):
        put(kind, lambda: (lambda r: [[int(r[i]), ut(r[i + 1], jd) if i + 1 < len(r) else None] for i in range(0, len(r), 2)])(getattr(p, kind)(jd, place)))

    def month():
        kw = {"amanta": not purn} if "amanta" in inspect.signature(p.masa).parameters else {}
        m, a = p.masa(jd, place, **kw)[:2]
        return [int(m), bool(a)]
    put("masa", month)
    put("elapsed_year", lambda: [int(x) for x in p.elapsed_year(jd, rec["masa"][0])])
    if err:
        rec["errors"] = err
    if shimmed:
        rec["shim"] = True
    print(json.dumps(rec))
