# ayanamsa_base_low

- Source: surendrajat/panchang at `ed3e4925`
- Faulty: `23.8267 deg at J2000`
- Fixed: `23.8635 deg at J2000`
- Trigger: every instant
- Replay: The commit changes 132.48 arcsec; the replay uses 132.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {
  "nakshatra_index": 2,
  "nakshatra_endings": 352,
  "yoga_index": 3,
  "yoga_endings": 362
 },
 "max_seconds": {
  "nakshatra_endings": 270.181,
  "yoga_endings": 77847.007
 },
 "any": 365
}
```
