# sunrise_from_0h_ut

- Source: webresh/drik-panchanga at `77f84a8e`
- Faulty: `rise_trans(jd, ...)`
- Fixed: `rise_trans(jd - tz/24, ...)`
- Trigger: local sunrise earlier than 0h UT of the civil date
- Replay: Same effect: the next morning's sunrise is returned.

Original program, Ujjain, Saka 1946, before against after the fix:

```json
{
 "days": {
  "rise": 365,
  "tithi_endings": 17,
  "nakshatra_index": 365,
  "nakshatra_endings": 350,
  "karana_index": 365
 },
 "max_seconds": {
  "rise": 0.498
 },
 "any": 365
}
```
fields the program cannot compute here: ['elapsed_year', 'karana', 'masa', 'nakshatra']
