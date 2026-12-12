# skipped_limb_missed

- Source: webresh/drik-panchanga at `77f84a8e`
- Faulty: `return only the first ending`
- Fixed: `append the second ending when the index jumps by 2`
- Trigger: a limb begins and ends between two sunrises
- Replay: The commit fixed Tithi and Nakshatra. Yoga was fixed separately in bfc581c; the replay includes Yoga, which widens the trigger.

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
