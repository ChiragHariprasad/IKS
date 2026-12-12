# leap_second_frozen

- Source: this repository at `2026-12-12`
- Faulty: `TT-UTC = 69.184 s at every epoch`
- Fixed: `TT-UTC from the leap-second table`
- Trigger: dates before 2017 (or after a future leap second)
- Replay: Named in the historical script but never implemented there.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {},
 "max_seconds": {},
 "any": 0
}
```
