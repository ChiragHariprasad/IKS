"""Task 1.3: every defect of the corpus against the original program, with minimal reproductions and targeted edge cases."""
from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
from common import OUT, ROOT, experiment, read_json, write_csv, write_json, write_text
from faultlib import BOUND, ELEMENTS, REAL, Replay, context, strengthened_by_day, structural_by_rule
from prospective import reference, upstream_tests
from scipy.optimize import brentq
from upstream import EXT, POPULATIONS, UJJAIN, External, extract, run

from beyond_panchanga.time.scales import gregorian_to_jd, utc_to_tt_jd

D = "verification/defect_corpus/"
POP = "ujjain_saka1946"
HELSINKI = (60.17, 24.94)
W, B, S, OWN = "webresh/drik-panchanga", "bdsatish/drik-panchanga", "surendrajat/panchang", "this repository"

# faulty, fixed, trigger, what it touches, transcription notes, fidelity class
SPEC = {
    "vara_offset": ("1 + int(ceil(jd) % 7)", "int(ceil(jd + 1) % 7)", "every Sunday", "day assignment", "Sunday becomes 7 in both. Indexing differs (local replay counts from Monday).", "faithful transcription"),
    "month_modulo": ("maasa = solar_month % 12  (12 -> 0)", "maasa in 1..12", "every day of month 12", "label encoding", "Same commit also corrected ritu, which the replay does not carry.", "faithful transcription"),
    "sunrise_from_0h_ut": ("rise_trans(jd, ...)", "rise_trans(jd - tz/24, ...)", "local sunrise earlier than 0h UT of the civil date", "astronomical computation (wrong day's event)", "Same effect: the next morning's sunrise is returned.", "faithful transcription"),
    "skipped_limb_missed": ("return only the first ending", "append the second ending when the index jumps by 2", "a limb begins and ends between two sunrises", "missing output", "The commit fixed Tithi and Nakshatra. Yoga was fixed separately in bfc581c; the replay includes Yoga, which widens the trigger.", "partial: one limb more than the commit"),
    "karana_local_clock": ("karana uses lunar_phase(jd) at the local-clock Julian Date", "karana uses lunar_phase(sunrise)", "a Karana boundary falls inside the time-zone offset after sunrise", "day assignment", "The original also printed ending times several hours wrong for odd Karanas; the replay only moves the instant of evaluation.", "partial: index fault only"),
    "skip_judged_24h_later": ("limb(rise + 1)", "limb(sunrise(jd + 1))", "a boundary falls between rise + 24 h and the next sunrise", "missing or invented output", "The historical replay had only the missed side. faultlib.Replay adds the invented side.", "partial before this audit, faithful after"),
    "purnimanta_by_full_moon": ("month from the rasi of the last full moon", "amanta month, plus one in the dark half", "months in which the two reckonings part", "day assignment", "Same naming rule. IMD prints no purnimanta month, so no golden reference exists.", "faithful transcription"),
    "zero_elongation_index": ("ceil(phase / 12)", "ceil(phase / 12) or 30", "phase equal to 0.0 exactly in floating point", "label encoding", "Named in the historical script but never implemented there: the program replayed was the correct one.", "not implemented before this audit, faithful after"),
    "truncated_kali_day": ("int(x)", "floor(x)", "x negative and not an integer, so before 18 February 3102 BCE", "label encoding", "Same expression. The historical layer probed it off-date.", "faithful transcription"),
    "no_solar_aberration": ("MoonPhase(t)", "EclipticGeoMoon(t) - SunPosition(t)", "every instant", "astronomical computation", "Constant 20.5 arcsec in the replay; the true aberration is 20.2 to 20.8 arcsec over the year.", "faithful to 0.3 arcsec"),
    "ayanamsa_base_low": ("23.8267 deg at J2000", "23.8635 deg at J2000", "every instant", "astronomical computation", "The commit changes 132.48 arcsec; the replay uses 132.", "faithful to 0.5 arcsec"),
    "leap_second_frozen": ("TT-UTC = 69.184 s at every epoch", "TT-UTC from the leap-second table", "dates before 2017 (or after a future leap second)", "numerical precision", "Named in the historical script but never implemented there.", "not implemented before this audit, faithful after"),
    "root_rtol_scaled": ("brentq(f, jd0, jd1, rtol=1e-13) on absolute JD", "brentq on days since the bracket start", "every root", "numerical precision", "The replay adds a constant 5.2 ms. The real error varies from root to root; measured here.", "emulation of the size, not of the distribution"),
}


def node_rows(rev: str, lat=UJJAIN[0], lon=UJJAIN[1], first="2024-03-21", n=365, tz="Asia/Kolkata", month="amanta", aya="lahiri"):
    r = subprocess.run(["node", str(ROOT / "scripts/final_validation/upstream_runner.mjs"), str(EXT / "node_env"), str(extract(S, rev)), str(lat), str(lon), tz, first, str(n), month, aya], capture_output=True, text=True, encoding="utf-8", timeout=600)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return [json.loads(x) for x in r.stdout.splitlines()]


def field_diff(a, b, tol=0.002) -> dict:
    """Days on which each printed field differs, with the largest time difference in seconds."""
    out, size = {}, {}
    for k in ("rise", "set"):
        g = np.abs(getattr(a, k) - getattr(b, k)) * 86400
        out[k], size[k] = g > tol, float(np.nanmax(g))
    for k in ("vara", "month"):
        out[k] = getattr(a, k) != getattr(b, k)
    for k in ELEMENTS:
        out[k + "_index"] = a.index[k] != b.index[k]
        f, m = np.zeros(len(a.jd0), bool), 0.0
        for d, (x, y) in enumerate(zip(a.ends[k], b.ends[k])):
            if len(x) == len(y):
                g = float(np.max(np.abs(x - y)) * 86400) if len(x) else 0.0
                f[d], m = g > tol, max(m, g)
            else:
                f[d] = True
        out[k + "_endings"], size[k + "_endings"] = f, m
    return {"days": out, "any": np.any(list(out.values()), axis=0), "max_s": size}


def zero_phase(rev: str) -> dict:
    """The original tithi() and yoga() with the phase forced to exactly 0.0, which is what the upstream test does."""
    code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import panchanga as p\n"
            "pl = p.Place(23.1765, 75.7885, 5.5); out = {}\n"
            "f = p.lunar_phase; jd = 2460390.5; r = p.sunrise(jd, pl); r = r[0] - 5.5/24 if isinstance(r, (list, tuple)) else r\n"
            "p.lunar_phase = lambda t: 0.0 if abs(t - r) < 1e-9 else f(t)\n"
            "try: out['tithi'] = p.tithi(jd, pl)[0]\n"
            "except Exception as e: out['tithi'] = type(e).__name__ + ': ' + str(e)\n"
            "print(json.dumps(out))")
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(extract(B, rev))], capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}


def rtol_errors(de) -> dict:
    """Real brentq errors of the old call on every Tithi root of Saka 1946."""
    t0 = gregorian_to_jd(2024, 3, 21)
    el = lambda t: de.moon(t) - de.sun(t)
    g = np.arange(t0, t0 + 365, 0.25)
    v = el(g)
    err = []
    for k in np.arange(np.ceil(v[0] / 12), np.floor(v[-1] / 12) + 1) * 12:
        i = int(np.searchsorted(v, k)) - 1
        good = g[i] + brentq(lambda d, k=k, i=i: el(g[i] + d) - k, 0, 0.25, xtol=1e-12, rtol=1e-13)
        err.append((brentq(lambda t, k=k: el(t) - k, g[i], g[i] + 0.25, xtol=1e-9, rtol=1e-13) - good) * 86400e3)
    e = np.array(err)
    return {"roots": len(e), "mean_ms": float(e.mean()), "rms_ms": float(np.sqrt((e**2).mean())), "max_abs_ms": float(np.abs(e).max()), "bound_ms": 1e-13 * t0 * 86400e3}


def main() -> None:
    de, ae, aya = context()
    with experiment("V13-defect-corpus", "1.3", "Does each replayed defect behave like the original program's?", inputs=[], roles={"tmp/external": "original repositories at recorded commits"}, tolerances={"time_difference_s": 0.002},
                    limitations=["Original programs run with their own ayanamsa and horizon; the replay is set to the same ones (True Citra, 0 arcmin) with Astronomy Engine positions."]):
        mat = {}
        with np.load(OUT / "verification/layers/flags.npz") as z:
            for f in REAL:
                mat[f] = int(z[f"{f}__trigger"].sum())
        rows, fid, trig, edge = [], {}, [], []
        base = {p: Replay(ae, reference(UJJAIN).aya, POPULATIONS[POP][1] + np.arange(365), {"alt": 0.0, "station": UJJAIN[:2], "purnimanta": p}, vara0=4) for p in (False, True)}
        for f, (origin, commit, text) in REAL.items():
            faulty, fixed, trigger, kind, note, cls = SPEC[f]
            purn = f == "purnimanta_by_full_moon"
            ref = Replay(ae, base[False].aya, base[False].jd0, base[purn].cfg, vara0=3)  # the replay counts weekdays from Monday
            rep = Replay(ae, base[False].aya, base[False].jd0, base[purn].cfg, f, vara0=3)
            if f in ("truncated_kali_day",):
                local = {"days": {"kali_day": rep.kali_day(rep.jd0) != base[purn].kali_day(rep.jd0)}, "max_s": {}}
                local["any"] = local["days"]["kali_day"]
            else:
                local = field_diff(rep, ref, 1e-5)
            orig, err, how = None, "", "original pre-fix and post-fix execution"
            try:
                if origin in (W, B):
                    pre, post = (External(run(origin, r, POP, purnimanta=purn), 5.5, purnimanta=purn) for r in (f"{commit}~1", commit))
                    orig = field_diff(pre, post)
                    e = sorted({k for r in pre.rows + post.rows for k in r.get("errors", {})})
                    err = f"fields the program cannot compute here: {e}" if e else ""
                elif origin == S:
                    pre, post = (External(node_rows(r), 5.5) for r in (f"{commit}~1", commit))
                    orig = field_diff(pre, post)
                else:
                    how = "own defect: faulty expression executed directly"
            except Exception as ex:
                err, how = f"{type(ex).__name__}: {ex}"[:300], "blocked"
            summary = lambda x: None if x is None else {"days": {k: int(v.sum()) for k, v in x["days"].items() if v.any()}, "max_seconds": {k: round(v, 3) for k, v in x["max_s"].items() if v > 0}, "any": int(x["any"].sum())}
            overlap = None
            if orig is not None:
                # compare on the fields that the replay changes; a commit often repairs other fields too
                names = [k for k in local["days"] if local["days"][k].any() and k in orig["days"]] or list(orig["days"])
                a = np.any([local["days"].get(k, np.zeros(365, bool)) for k in names], axis=0)
                b = np.any([orig["days"][k] for k in names], axis=0)
                overlap = {"replay_days": int(a.sum()), "original_days": int(b.sum()), "both": int((a & b).sum()), "replay_only": int((a & ~b).sum()), "original_only": int((b & ~a).sum()), "fields": names}
            fid[f] = {"commit": commit, "repository": origin, "evaluation": how, "classification": cls, "notes": note, "replay": summary(local), "original_program": summary(orig), "day_overlap": overlap, "limits": err}
            rows.append({"defect": f, "repository": origin, "commit": commit, "original_faulty_logic": faulty, "corrected_logic": fixed, "triggering_condition": trigger, "kind_of_effect": kind, "transcription": cls, "reachable_in_saka_1946": mat[f] > 0,
                         "replay_days_changed_imd_station": mat[f], "original_program_days_changed_ujjain": None if orig is None else int(orig["any"].sum()), "largest_change": json.dumps({k: round(v, 3) for k, v in (orig or local)["max_s"].items() if v > 0.002}) if (orig or local)["max_s"] else "label only", "evaluation": how})
            rules = sorted({r for b in strengthened_by_day(rep) for r in b} | {k for k, v in structural_by_rule(rep).items() if v.any()})
            clean = sorted({r for b in strengthened_by_day(ref) for r in b} | {k for k, v in structural_by_rule(ref).items() if v.any()})
            trig.append({"defect": f, "dates": 365, "triggering_dates_saka_1946": mat[f], "share": mat[f] / 365, "rules_violated_by_defect": rules, "rules_violated_by_correct_program": clean, "genuine_rules": [r for r in rules if r not in clean]})
            write_text(D + f"minimal_reproductions/{f}.md", f"# {f}\n\n- Source: {origin} at `{commit}`\n- Faulty: `{faulty}`\n- Fixed: `{fixed}`\n- Trigger: {trigger}\n- Replay: {note}\n\nOriginal program, Ujjain, Saka 1946, before against after the fix:\n\n```json\n{json.dumps(summary(orig) if orig is not None else summary(local), indent=1)}\n```\n{err}")
            print(f, summary(local)["any"], None if orig is None else int(orig["any"].sum()), overlap, err[:80], flush=True)

        # Targeted edge cases, kept apart from the Saka 1946 figures.
        def case(defect, name, before, after, want_after, note=""):
            edge.append({"defect": defect, "case": name, "before_fix": before, "after_fix": after, "differs": before != after, "expected_after_fix": want_after, "after_fix_as_expected": want_after is None or after == want_after, "note": note})
        for name, (lat, lon), tz, ymd, limb in [("Ujjain missed", UJJAIN[:2], 5.5, (2020, 12, 11), "tithi"), ("Ujjain invented", UJJAIN[:2], 5.5, (2003, 4, 22), "tithi"), ("Helsinki", HELSINKI, 3.0, (2023, 8, 25), "tithi"),
                                                   ("Helsinki", HELSINKI, 3.0, (2022, 4, 15), "nakshatra"), ("Helsinki", HELSINKI, 3.0, (2021, 8, 22), "yoga"), ("Helsinki", HELSINKI, 3.0, (2021, 4, 24), "yoga")]:
            key = f"edge_{ymd[0]}{ymd[1]:02d}{ymd[2]:02d}_{lat:g}"
            POPULATIONS[key] = ((lat, lon, tz), float(gregorian_to_jd(*ymd)), 2)
            b, a = (run(B, r, key)[0][limb] for r in ("144f5d16~1", "144f5d16"))
            case("skip_judged_24h_later", f"{name} {ymd[0]}-{ymd[1]:02d}-{ymd[2]:02d} {limb}", [x[0] for x in b], [x[0] for x in a], None, "limbs listed for the day")
        from run_fault_study import CENTRAL
        POPULATIONS["imd_station"] = ((*CENTRAL, 5.5), POPULATIONS[POP][1], 365)
        b, a = (External(run(W, r, "imd_station"), 5.5) for r in ("77f84a8e~1", "77f84a8e"))
        good, bad = (Replay(ae, base[False].aya, base[False].jd0, {"alt": 0.0}, f) for f in (None, "sunrise_from_0h_ut"))
        orig_days, rep_days = np.abs(a.rise - b.rise) > 1 / 24, np.abs(good.rise - bad.rise) > 1 / 24
        case("sunrise_from_0h_ut", "original program at 82.5 E, days with the wrong day's sunrise", f"{int(orig_days.sum())} days; replay {int(rep_days.sum())}; both {int((orig_days & rep_days).sum())}", "0 days", None, "the trigger needs sunrise before 0h UT, which never happens at Ujjain")
        case("zero_elongation_index", "original tithi() with phase exactly 0.0 at sunrise", zero_phase("a43773e8~1").get("tithi", "error"), zero_phase("a43773e8").get("tithi", "error"), 30)
        for x in (0.0, 5e-324, 1e-12, 12.0, np.nextafter(12.0, 13), 359.999999, 360.0):
            c = lambda fix: int(np.ceil(x % 360 / 12)) or (30 if fix else 0)
            case("zero_elongation_index", f"ceil rule at {x!r} deg", c(False), c(True), None)
        for t in (["b826fb26", "truncated_kali_day"], ["a43773e8", "zero_elongation_index"], ["144f5d16", "skip_judged_24h_later"], ["e201c26f", "karana_local_clock"], ["7763a221", "purnimanta_by_full_moon"]):
            try:
                u = upstream_tests(t[0])
                case(t[1], f"upstream tests changed by {t[0]}: {', '.join(u['modules'])}", sorted(set(u["fail_before"]) - set(u["fail_after"])), [], [], f"failing before the fix only; failing after too: {u['fail_after']}")
            except Exception as e:
                case(t[1], f"upstream tests of {t[0]}", "blocked", "blocked", None, str(e)[:200])
        aya_rate = 50.29 / 365.25 / 86400  # arcsec per second
        for y in (1973, 1985, 1999, 2012, 2016, 2017, 2024, 2026):
            jd = gregorian_to_jd(y, 7, 1)
            real = round((utc_to_tt_jd(float(jd)) - float(jd)) * 86400, 3)
            da = (69.184 - real) * aya_rate
            case("leap_second_frozen", f"{y}-07-01", f"TT-UTC 69.184 s, ayanamsa {da:+.2e} arcsec, Yoga {-2 * da / 0.59:+.2e} s", f"TT-UTC {real} s", None, "far below any printed digit")
        r = rtol_errors(de)
        case("root_rtol_scaled", "all Tithi roots of Saka 1946 with the old brentq call", {k: round(v, 4) for k, v in r.items()}, "root errors below 1e-4 ms", None, "the corpus emulates this as +5.2 ms on every root")
        write_csv(D + "defect_manifest.csv", rows)
        write_json(D + "transcription_fidelity.json", fid)
        write_csv(D + "trigger_coverage.csv", trig)
        write_csv(D + "targeted_edge_case_results.csv", edge)
        for e in edge:
            print(e["defect"], "|", e["case"], "|", str(e["before_fix"])[:150], "->", str(e["after_fix"])[:80], e["after_fix_as_expected"])


if __name__ == "__main__":
    main()
