# Interpretation & Source Review Record

**Review Scope:** Phase 2 source audit of candidate profiles (*Ārya-pakṣa*, *Saura-pakṣa*, *Ārdharātrika-pakṣa*, and *IMD Rashtriya Panchang 1948 SE*).  
**Reviewer Status:** Engineering/Computational Verification Audit (`2026-12-03`; flagged for secondary Indological domain scholar sign-off prior to journal submission).

## Key Interpretation Decisions

1. **Strict Primary-Text Completeness (`arya_paksa_strict_v1` vs. `arya_paksa_commentary_v1`):**
   - *Āryabhaṭīya* explicitly defines `mahāyuga = 4,320,000` years, `civil_days = 1,577,917,500`, revolution counts (`Gītikāpāda 1–2`), equal *yugapāda* division (`Gītikāpāda 3`), Laṅkā sunrise epoch (`Gītikāpāda 2`), Sun *mandocca = 78°` (`Gītikāpāda 7/9`), and constant *manda* epicycles `13.5°` (Sun) and `31.5°` (Moon) (`Gītikāpāda 8–9`), plus Kaliyuga initial positions via `0.75 * mahāyuga` (`Bhāskara I`).
   - It does **not** explicitly enumerate the 27 Yogas, the 60-slot Karaṇa mapping, or regional *Amānta*/*Pūrṇimānta* month naming. Accordingly, `arya_paksa_strict_v1` marks those calendar-assignment fields `unresolved` (preventing any claim of "100% primary-text complete"), while `arya_paksa_commentary_v1` explicitly records the standard Siddhāntic/Dharmaśāstra augmentation (`SS 2.65, 2.67–69`) as `inferred` / `documented_via_commentary`.

2. **Epoch vs. Civil Day Boundary Separation in *Sūrya-siddhānta* (`saura_paksa_burgess_v1`):**
   - `SS 1.50` explicitly computes *ahargaṇa* at **midnight** at Laṅkā (`laṅkāyāṃ ārdharātrikaḥ`), whereas `SS 1.36` defines terrestrial civil days from **sunrise to sunrise** (`udayād udayaṃ bhānor`).
   - Our framework separates `epoch_moment: midnight` (astronomical mean-motion base) from `civil_day_critical_instant: sunrise` vs. `midnight` scenario branches, preventing historical conflation.
   - `SS 1.41` + `1.45–47` yields Sun *mandocca* `77°07'48"` at Kaliyuga start (`387` revs/kalpa over `1,955,880,000` years); Burgess/commentary notes around `77°15'`–`77°17'` are recorded as an explicit `disputed` / documented variant interval rather than silently overwritten.

3. **IMD 1948 SE Sunrise Definition (`imd_modern_de440_lahiri_v1`):**
   - Official PAC explanation (`en/explanation`) specifies upper-limb sunrise with horizontal refraction `31'` + solar semidiameter `16'` = `47'` (`-0.783333°`). This differs by `3'` (`-0.05°`) from the common textbook approximation `-0.833°` (`50'`). Both are modeled explicitly as separate observer/sunrise-definition factors.
