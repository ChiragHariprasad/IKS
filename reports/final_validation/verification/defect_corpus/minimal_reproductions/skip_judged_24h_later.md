# skip_judged_24h_later

- Source: bdsatish/drik-panchanga at `144f5d16`
- Faulty: `limb(rise + 1)`
- Fixed: `limb(sunrise(jd + 1))`
- Trigger: a boundary falls between rise + 24 h and the next sunrise
- Replay: The historical replay had only the missed side. faultlib.Replay adds the invented side.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {},
 "max_seconds": {},
 "any": 0
}
```
