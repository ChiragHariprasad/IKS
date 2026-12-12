# root_rtol_scaled

- Source: this repository at `2026-12-12`
- Faulty: `brentq(f, jd0, jd1, rtol=1e-13) on absolute JD`
- Fixed: `brentq on days since the bracket start`
- Trigger: every root
- Replay: The replay adds a constant 5.2 ms. The real error varies from root to root; measured here.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {
  "tithi_endings": 353,
  "nakshatra_endings": 350,
  "yoga_endings": 362,
  "karana_endings": 365
 },
 "max_seconds": {
  "tithi_endings": 0.005,
  "nakshatra_endings": 0.005,
  "yoga_endings": 0.005,
  "karana_endings": 0.005
 },
 "any": 365
}
```
