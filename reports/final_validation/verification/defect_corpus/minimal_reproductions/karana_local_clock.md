# karana_local_clock

- Source: bdsatish/drik-panchanga at `e201c26f`
- Faulty: `karana uses lunar_phase(jd) at the local-clock Julian Date`
- Fixed: `karana uses lunar_phase(sunrise)`
- Trigger: a Karana boundary falls inside the time-zone offset after sunrise
- Replay: The original also printed ending times several hours wrong for odd Karanas; the replay only moves the instant of evaluation.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {
  "karana_index": 176,
  "karana_endings": 202
 },
 "max_seconds": {
  "karana_endings": 48143.0
 },
 "any": 202
}
```
