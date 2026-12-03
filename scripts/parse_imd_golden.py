"""Parse downloaded IMD PAC Rashtriya Panchang 1948 SE (2026-27) HTML pages into verified golden vectors."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "external_manifests" / "imd_1948se_raw"
GOLDEN_DIR = ROOT / "data" / "golden_vectors"

MONTH_SLUGS = [
    ("chaitra", 1, 2026),
    ("vaishaka", 2, 2026),
    ("jyaishtha", 3, 2026),
    ("ashadha", 4, 2026),
    ("sravana", 5, 2026),
    ("bhadra", 6, 2026),
    ("asvina", 7, 2026),
    ("kartika", 8, 2026),
    ("agrahayana", 9, 2026),
    ("pausha", 10, 2026),
    ("magha", 11, 2027),
    ("phalguna", 12, 2027),
]

MONTH_NAMES_GREG = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}


def clean_text(html: str) -> str:
    s = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", s).strip()


def parse_hm(tok: str) -> float | None:
    """Parse '6:02', 'h. 21-17', '28-14', '21:17' into decimal IST hours."""
    m = re.search(r"(\d{1,2})\s*[-:]\s*(\d{2})", tok)
    if not m:
        return None
    return int(m.group(1)) + int(m.group(2)) / 60.0


def extract_field(modal_html: str, label: str) -> str:
    m = re.search(rf"<strong>\s*{re.escape(label)}:\s*</strong>\s*([^<]+)", modal_html, re.I)
    return clean_text(m.group(1)) if m else ""


def parse_daily_months() -> list[dict]:
    records: list[dict] = []
    start_greg = date(2026, 3, 22)
    day_offset = 0
    for slug, saka_month_num, _ in MONTH_SLUGS:
        html = (RAW_DIR / f"{slug}.html").read_text(encoding="utf-8", errors="replace")
        # Split by id="dayModal..."
        modals = re.split(r'<div[^>]+id="dayModal\d+"', html)[1:]
        for idx, chunk in enumerate(modals, start=1):
            # Take up to next modal or reasonable limit
            block = chunk[:6000]
            kali_str = extract_field(block, "Kali Ahargana")
            jd_str = extract_field(block, "Julian Day")
            sunrise_str = extract_field(block, "Sunrise")
            sunset_str = extract_field(block, "Sunset")
            tithi_str = extract_field(block, "Tithi")
            nak_str = extract_field(block, "Nakshatra")
            yoga_str = extract_field(block, "Yoga")
            karana_str = extract_field(block, "Karana")

            greg_date = start_greg + timedelta(days=day_offset)
            day_offset += 1

            records.append(
                {
                    "case_id": f"IMD-1948SE-{greg_date.isoformat()}",
                    "gregorian_date": greg_date.isoformat(),
                    "saka_month": slug,
                    "saka_day": idx,
                    "kali_ahargana": int(kali_str) if kali_str.isdigit() else None,
                    "julian_day_0h_ist": float(jd_str) if jd_str else None,
                    "sunrise_ist_raw": sunrise_str,
                    "sunrise_ist_hours": parse_hm(sunrise_str),
                    "sunset_ist_raw": sunset_str,
                    "sunset_ist_hours": parse_hm(sunset_str),
                    "tithi_raw": tithi_str,
                    "tithi_end_ist_hours": parse_hm(tithi_str),
                    "nakshatra_raw": nak_str,
                    "nakshatra_end_ist_hours": parse_hm(nak_str),
                    "yoga_raw": yoga_str,
                    "yoga_end_ist_hours": parse_hm(yoga_str),
                    "karana_raw": karana_str,
                    "source_url": f"https://packolkata.imd.gov.in/panchang/en/{slug}",
                    "location": "IMD_Central_Station",
                }
            )
    return records


def parse_solar_transits() -> list[dict]:
    html = (RAW_DIR / "transist_rasis.html").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"<h5[^>]*>\s*Sun\s*</h5>.*?<tr><td colspan", html, re.S | re.I)
    if not m:
        # fallback up to Mercury
        i0 = html.find(">Sun<")
        i1 = html.find(">Mercury<")
        section = html[i0:i1]
    else:
        section = m.group(0)
    rows = re.findall(r"<tr>(.*?)</tr>", section, re.S | re.I)
    transits: list[dict] = []
    rasi_order = [
        "Mesha", "Vrisha", "Mithuna", "Karkata", "Simha", "Kanya",
        "Tula", "Vrishchika", "Dhanus", "Makara", "Kumbha", "Mina",
    ]
    for row in rows:
        cols = [clean_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
        if len(cols) >= 11 and cols[1] in rasi_order:
            rasi = cols[1]
            date_tok = cols[9]
            time_tok = cols[10]
            dm = re.match(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", date_tok)
            tm = re.match(r"(\d{1,2}):(\d{2})", time_tok)
            if dm and tm:
                d_iso = date(int(dm.group(3)), MONTH_NAMES_GREG[dm.group(2).lower()], int(dm.group(1))).isoformat()
                ist_h = int(tm.group(1)) + int(tm.group(2)) / 60.0
                rasi_idx = rasi_order.index(rasi)
                transits.append(
                    {
                        "case_id": f"IMD-TRANSIT-{d_iso}-{rasi}",
                        "rasi": rasi,
                        "target_sidereal_lon_deg": float(rasi_idx * 30),
                        "gregorian_date": d_iso,
                        "ist_time_raw": time_tok,
                        "ist_hours": ist_h,
                        "source_url": "https://packolkata.imd.gov.in/panchang/en/transist_rasis",
                    }
                )
    return transits


def main() -> None:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    daily = parse_daily_months()
    transits = parse_solar_transits()
    (GOLDEN_DIR / "imd_1948se_daily.json").write_text(json.dumps(daily, indent=2), encoding="utf-8")
    (GOLDEN_DIR / "imd_1948se_transits.json").write_text(json.dumps(transits, indent=2), encoding="utf-8")
    print(f"Parsed {len(daily)} daily IMD 1948 SE records and {len(transits)} solar rasi transits")
    if daily:
        print("Sample day 0:", daily[0])
        print("Sample day -1:", daily[-1])
    if transits:
        print("Sample transit 0:", transits[0])


if __name__ == "__main__":
    main()
