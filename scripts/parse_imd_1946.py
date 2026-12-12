"""Extract the Saka 1946 (2024-25) held-out reference from IMD's Sanskrit Rashtriya Panchang PDF.

Usage: python scripts/parse_imd_1946.py data/external_manifests/SanskritRP2425.zip
Only numeric facts and labels are written; the PDF itself is not redistributed.
Needs Poppler's pdftotext (24.08 used here); other extractors drop glyphs.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "golden_vectors" / "imd_1946_heldout.json"
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
GH = r"घं\s*\.\s*"  # 'gh.' (hours) marker

# Glyph-damaged but unambiguous stems as they appear in the PDF text layer.
TITHI = [("अमाव", 30), ("पू", 15), ("प्रितपद", 1), ("िद्वतीया", 2), ("तृतीया", 3), ("चतुथ", 4), ("चतुदर्शी", 14),
         ("त्रयोदशी", 13), ("द्वादशी", 12), ("एकादशी", 11), ("दशमी", 10), ("नवमी", 9), ("अ", 8), ("स", 7), ("ष", 6), ("प", 5)]
MONTH = [("चैत्र", 0), ("वैशाख", 1), ("ै", 2), ("आषाढ", 3), ("श्रावण", 4), ("भाद्र", 5), ("आ", 6), ("काितर्क", 7),
         ("मागर्शीषर्", 8), ("पौष", 9), ("माघ", 10), ("फा", 11)]

VARA = ["सोम", "मङ्गल", "बुध", "गुरु", "शुक्र", "शिन", "रिव"]  # Monday = 0, as datetime.weekday()


def lookup(table, text):
    return next(v for k, v in table if text.startswith(k))


def clocks(text):
    """All 'H-MM' IST clock readings after an hours marker, as decimal hours."""
    return [int(h) + int(m) / 60 for h, m in re.findall(GH + r"(\d{1,2})-(\d{2})(?!-?\d)", text)]


def parse_day(block: str, day: date) -> dict:
    b = re.sub(r"\s+", " ", block)

    def section(start, stop):
        m = re.search(start + r"(.*?)(?:" + stop + ")", b)
        return m.group(1) if m else ""

    tithi = section(r"ित ?थः ?: ?", r"नक्षत्रम्")
    m = re.match(r"\(([^)]*)\) ?(.*)", tithi)
    month, rest = m.group(1).strip(), m.group(2)
    krishna = "कृ" in month
    # A day prints one label, or two joined by 'tatah' (then).
    labels = [lookup(TITHI, part.strip().removeprefix("(").split(")")[-1].strip()) for part in rest.split("ततः")]
    idx = [n if n == 30 else n + 15 * krishna for n in labels]
    hms = r"घं ?\. ?(\d+)-(\d+)-(\d+)"
    sid = re.search(r"मध?्?य?ा?.{0,12}ः ?\) ?: ?" + hms, b) or re.search(r"िवषुवकालः.{0,20}?" + hms, b)
    eot = re.search(r"कालसमीकरणम् ?: ?([-+]?) ?(\d+) ?म ?\. ?(\d+) ?से", b)
    noon = re.search(r"म िदनम् के.{0,16}?" + hms, b)
    secs = lambda g: int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2])
    rise = re.search(r"सूय दयः ?: ?" + GH + r"(\d+)-(\d+)", b)
    sset = re.search(r"सूयार् मनम् ?: ?" + GH + r"(\d+)-(\d+)", b)
    karana = section(r"करणम् ?: ?", r"च ः ?:")
    return {
        "gregorian_date": day.isoformat(),
        "sunrise_ist_hours": int(rise[1]) + int(rise[2]) / 60,
        "sunset_ist_hours": int(sset[1]) + int(sset[2]) / 60,
        "lunar_month_index": lookup(MONTH, month),
        "krishna_paksha": krishna,
        "adhika_marked": "अ धक" in tithi or "अिधक" in tithi,
        "tithi_index_at_sunrise": idx[0],
        "tithi_index_second": idx[1] if len(idx) > 1 else None,
        "tithi_end_ist_hours": clocks(tithi),
        "nakshatra_end_ist_hours": clocks(section(r"नक्षत्रम् ?: ?", r"योगः")),
        "yoga_end_ist_hours": clocks(section(r"योगः ?: ?", r"करणम्")),
        "karana_end_ist_hours": clocks(karana),
        "local_noon_central_station_ist_s": secs(noon.groups()) if noon else None,
        "equation_of_time_s": (-1 if eot and eot[1] == "-" else 1) * (int(eot[2]) * 60 + int(eot[3])) if eot else None,
        "sidereal_time_at_noon_s": secs(sid.groups()) if sid else None,
    }


def parse_longitudes(pages: list[str]) -> dict[str, dict[str, float]]:
    """Daily 00:00 TT (printed 05:29 IST) nirayana longitudes of the Sun and Moon, to 1 arcsec.

    Each row holds two Saka months: (saka, nirayana, Gregorian day, Sun s d m s, Moon s d m s) x 2.
    The Saka-month start dates fix the calendar month; the printed Gregorian day checks it.
    """
    starts = [date(2024, 3, 21), date(2024, 4, 21), date(2024, 5, 22), date(2024, 6, 22), date(2024, 7, 23),
              date(2024, 8, 23), date(2024, 9, 23), date(2024, 10, 23), date(2024, 11, 22), date(2024, 12, 22),
              date(2025, 1, 21), date(2025, 2, 20), date(2025, 3, 22), date(2025, 4, 21)]
    out: dict[str, dict[str, float]] = {}
    for p, page in enumerate(pages):
        for line in page.splitlines():
            v = [int(x) for x in re.findall(r"\d+", line)]
            if len(v) not in (11, 22) or v[0] > 31:
                continue
            # A Gregorian month name can push the right half onto a line of its own.
            first = 1 if len(v) == 11 and re.search(r"\d", line).start() > 60 else 0
            for half in range(len(v) // 11):
                saka, _, greg, *lon = v[11 * half:11 * half + 11]
                day = starts[2 * p + half + first] + timedelta(days=saka - 1)
                if day.day != greg:
                    raise ValueError(f"Gregorian day mismatch on longitude page {p}: {line!r}")
                dms = lambda q: q[0] * 30 + q[1] + q[2] / 60 + q[3] / 3600
                out[day.isoformat()] = {"sun_nirayana_deg": dms(lon[:4]), "moon_nirayana_deg": dms(lon[4:])}
    return out


def main() -> None:
    zpath = Path(sys.argv[1])
    raw = zpath.read_bytes()
    with zipfile.ZipFile(zpath) as z, tempfile.TemporaryDirectory() as td:
        name = next(n for n in z.namelist() if n.lower().endswith(".pdf"))
        pdf = Path(td) / "rp.pdf"
        pdf.write_bytes(z.read(name))
        pdftotext = sys.argv[2] if len(sys.argv) > 2 else "pdftotext"
        txt = subprocess.check_output([pdftotext, "-layout", "-enc", "UTF-8", str(pdf), "-"]).decode("utf-8")
    txt = txt.translate(DIGITS).replace("\r", "")
    pages = txt.split("\f")

    blocks = re.split(r"(?=जुिलयानिदवसः\s*:\s*24\d{5}\.5\s*\n)", txt)
    days = []
    for prev, block in zip(blocks, blocks[1:]):
        jd = float(re.search(r"24\d{5}\.5", block).group())
        day = date(2024, 3, 21) + timedelta(days=int(jd - 2460390.5))
        rec = parse_day(block, day)
        rec["vara_index"] = [w for _, w in sorted((prev.rfind(k + "वासर"), i) for i, k in enumerate(VARA))][-1]
        days.append(rec)
    assert len(days) == 396 and all(
        date.fromisoformat(b["gregorian_date"]) - date.fromisoformat(a["gregorian_date"]) == timedelta(days=1)
        for a, b in zip(days, days[1:])
    ), "daily blocks must be 396 consecutive days"

    lon = parse_longitudes(pages[170:177])
    ayanamsa = [int(d) + int(m) / 60 + int(s) / 3600 for d, m, s in
                re.findall(r"सूयर्ः.*अयनांशः.*?:\s*(\d+)°\s*(\d+)\W\s*(\d+)\W", txt)]
    payload = {
        "source": "Rashtriya Panchang (Sanskrit), 1946 SE (2024-25), IMD Positional Astronomy Centre",
        "source_url": "https://packolkata.imd.gov.in/download/SanskritRP2425.zip",
        "archive_sha256": hashlib.sha256(raw).hexdigest(),
        "times": "IST decimal hours from 0h of the Gregorian date; values above 24 fall on the next date",
        "printed_true_ayanamsa_deg": ayanamsa,
        "daily": days,
        "longitudes_0h_tt": lon,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    n = {k: sum(len(d[k]) for d in days) for k in days[0] if k.endswith("end_ist_hours")}
    missing = {k: sum(d[k] is None for d in days) for k in ("local_noon_central_station_ist_s", "equation_of_time_s", "sidereal_time_at_noon_s")}
    print(f"{len(days)} days, {len(lon)} longitude pairs, {len(ayanamsa)} ayanamsas, endings {n}, missing {missing}")


if __name__ == "__main__":
    main()
