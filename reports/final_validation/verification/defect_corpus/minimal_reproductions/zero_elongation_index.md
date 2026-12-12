# zero_elongation_index

- Source: bdsatish/drik-panchanga at `a43773e8`
- Faulty: `ceil(phase / 12)`
- Fixed: `ceil(phase / 12) or 30`
- Trigger: phase equal to 0.0 exactly in floating point
- Replay: Named in the historical script but never implemented there: the program replayed was the correct one.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {},
 "max_seconds": {},
 "any": 0
}
```
