# truncated_kali_day

- Source: bdsatish/drik-panchanga at `b826fb26`
- Faulty: `int(x)`
- Fixed: `floor(x)`
- Trigger: x negative and not an integer, so before 18 February 3102 BCE
- Replay: Same expression. The historical layer probed it off-date.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {},
 "max_seconds": {},
 "any": 0
}
```
