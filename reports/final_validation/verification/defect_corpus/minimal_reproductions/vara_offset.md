# vara_offset

- Source: webresh/drik-panchanga at `ad6c4f89`
- Faulty: `1 + int(ceil(jd) % 7)`
- Fixed: `int(ceil(jd + 1) % 7)`
- Trigger: every Sunday
- Replay: Sunday becomes 7 in both. Indexing differs (local replay counts from Monday).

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
