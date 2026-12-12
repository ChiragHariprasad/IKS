# month_modulo

- Source: webresh/drik-panchanga at `ad6c4f89`
- Faulty: `maasa = solar_month % 12  (12 -> 0)`
- Fixed: `maasa in 1..12`
- Trigger: every day of month 12
- Replay: Same commit also corrected ritu, which the replay does not carry.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {
  "vara": 52,
  "month": 40
 },
 "max_seconds": {},
 "any": 86
}
```
fields the program cannot compute here: ['elapsed_year']
