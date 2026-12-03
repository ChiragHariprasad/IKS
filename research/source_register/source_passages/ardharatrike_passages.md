# Verified Source Passages — *Ārdharātrika-pakṣa* (*Khaṇḍakhādyaka* & *Mahābhāskarīya*)

- **Primary & Critical Editions:**
  - **SRC-KKH-CHATTERJEE1970:** Brahmagupta (665 CE), *The Khaṇḍakhādyaka of Brahmagupta, with the Commentary of Bhaṭṭotpala*, ed. & tr. Bina Chatterjee, 2 vols. (Calcutta, 1970).
  - **SRC-MBH-SHUKLA1960:** Bhāskara I (c. 629 CE), *Mahābhāskarīya*, ed. & tr. Kripa Shankar Shukla (Department of Mathematics, Lucknow University, 1960), Chapter 7.
  - **SRC-CMP-2024:** Cidambi, Montelle, and Plofker (2024), *J. Hist. Astron.* 55(4), Table 1 (*pakṣa* parameter synthesis); Billard (1971), *L'Astronomie indienne*.

## Audited Textual Rules & Constants

1. **Epoch & Civil Days (`EV-ARD-01`):**
   - Midnight (*ārdharātrika*) epoch at the Laṅkā meridian (6 hours prior to Āryabhaṭa's sunrise epoch: midnight between 17 and 18 February 3102 BCE Julian), with **$D = 1{,}577{,}917{,}800$ civil (*sāvana*) days** per *mahāyuga* of $4{,}320{,}000$ years (*Mahābhāskarīya* Ch. 7; *Khaṇḍakhādyaka* Ch. 1; contrasted with *audayika* $1{,}577{,}917{,}500$ by $+300$ days).
2. **Lunar Apogee & Node (`EV-ARD-02`):**
   - **Moon revolutions:** $57{,}753{,}336$ per *mahāyuga*; **lunar apogee (*candramandocca*):** $488{,}219$; **lunar node (*pāta*):** $-232{,}226$ retrograde (shared across Ārya-*audayika* and *Ārdharātrika* systems; cf. *Mahābhāskarīya* Ch. 7 and Cidambi et al. 2024 Table 1).
3. **Solar *Mandocca* Variant (`EV-ARD-03`):**
   - *Khaṇḍakhādyaka* Part I (`KKh I.13`, reproducing the *Ārdharātrika* rule) gives solar *mandocca* $= 80^\circ$ ($2^\text{s} 20^\circ$). Later, *Uttara-Khaṇḍakhādyaka* (`UKKh IV.4`) revises solar *mandocca* to $77^\circ$ ($2^\text{s} 17^\circ$). Recorded as discrete textual readings rather than a continuous range.
4. **Manda Epicycle Circumferences (`EV-ARD-04`):**
   - *Khaṇḍakhādyaka* Ch. 1 and *Mahābhāskarīya* Ch. 7 give constant *manda* epicycles of **$14^\circ$ for the Sun** and **$31^\circ$ for the Moon** (out of $360^\circ$; contrasted with Ārya-pakṣa $13.5^\circ$ / $31.5^\circ$ and Saura pulsating $14^\circ$–$13^\circ 40'$ / $32^\circ$–$31^\circ 40'$).
5. **Distinction Between Primary/Transmission Constants & Inferred Downstream Assignment (`EV-ARD-05`):**
   - Calendar-assignment rules not uniquely prescribed by *KKh*/*MBh* (downstream 27-Yoga / 60-slot Karaṇa enumeration `SS 2.65–69`, continuous trigonometry vs. tabular $R\sin$, *Amānta* month naming) are explicitly tagged `status: inferred` in `ardharatrike_paksa_v1.yaml` (`28 documented + 8 inferred = 36 fields`).
