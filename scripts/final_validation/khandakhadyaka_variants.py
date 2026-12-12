"""Task 3.2: which way of working gives Brahmagupta's twelve tabulated equations? Epicycles 14 and 31 degrees are fixed throughout."""
import math

from common import experiment, write_csv, write_json

PRINTED = {"sun": (35, 67, 95, 116, 129, 134), "moon": (77, 148, 209, 256, 286, 296)}
EPICYCLE = {"sun": 14, "moon": 31}
R150 = (39, 75, 106, 130, 145, 150)  # the six sines at 15-degree steps, differences 39 36 31 24 15 5
R3438 = (890, 1719, 2431, 2978, 3321, 3438)  # every fourth entry of the 24-sine table
SINES = {"continuous": lambda i: math.sin(math.radians(15 * (i + 1))), "R = 3438, 24 sines": lambda i: R3438[i] / 3438, "R = 150, 6 sines": lambda i: R150[i] / 150}
ROUND = {"nearest": lambda x: math.floor(x + 0.5), "truncated": math.floor}


def main() -> None:
    with experiment("C32-working-variants", "3.2", "Do linear or inverse-sine corrections, sine tables or truncation give the printed integers?",
                    frozen={"epicycles_deg": EPICYCLE, "sines": list(SINES), "corrections": ["inverse sine", "linear"], "rounding": list(ROUND)},
                    limitations=["Twelve variants on twelve integers that were already known. A full match shows that a working is possible, not that it was used.", "All anomalies are tabulated nodes, so interpolation between sines cannot matter.", "The R = 150 sines are quoted from general knowledge of the text and were not checked on a source page here."]):
        rows = []
        for s, sine in SINES.items():
            for c in ("inverse sine", "linear"):
                for r, rnd in ROUND.items():
                    val = {b: [60 * math.degrees(math.asin(e / 360 * sine(i)) if c == "inverse sine" else e / 360 * sine(i)) for i in range(6)] for b, e in EPICYCLE.items()}
                    miss = [f"{b} {15 * (i + 1)}: {x:.3f} printed {PRINTED[b][i]}" for b in val for i, x in enumerate(val[b]) if rnd(x) != PRINTED[b][i]]
                    rows.append({"sines": s, "correction": c, "rounding": r, "equal": 12 - len(miss), "of": 12, "mismatches": miss})
                    print(rows[-1])
        write_csv("classical/khandakhadyaka/working_variants.csv", rows)
        write_json("classical/khandakhadyaka/working_variants_summary.json", {"profile_working": next(r for r in rows if r["sines"] == "continuous" and r["correction"] == "inverse sine" and r["rounding"] == "nearest"), "complete_matches": [r for r in rows if r["equal"] == 12]})


if __name__ == "__main__":
    main()
