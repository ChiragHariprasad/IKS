# no_solar_aberration

- Source: surendrajat/panchang at `cd959562`
- Faulty: `MoonPhase(t)`
- Fixed: `EclipticGeoMoon(t) - SunPosition(t)`
- Trigger: every instant
- Replay: Constant 20.5 arcsec in the replay; the true aberration is 20.2 to 20.8 arcsec over the year.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {
  "tithi_endings": 353,
  "karana_endings": 365
 },
 "max_seconds": {
  "tithi_endings": 47.179,
  "karana_endings": 47.224
 },
 "any": 365
}
```
