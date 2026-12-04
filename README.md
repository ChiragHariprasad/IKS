# Beyond Panchanga Calculation

**A Variant-Aware, Source-Grounded Framework for Reproducible Reconstruction, Verification, and Discrepancy Attribution in Indian Lunisolar Calendars**

> *Core Principle:* A difference between two Indian calendrical outputs is a question to investigate, not a defect to assume.

## Overview

This repository houses the computational framework, source-grounded profile registry, W3C PROV evidence ledger, verification suite, compatibility-constrained discrepancy attribution engine, uncertainty/sensitivity analyzer, reproducible benchmark scripts (`E1`–`E7`), FastAPI research API, React/TypeScript Research Workbench UI, and *IEEE Access* manuscript sources.

## Architectural Separation

1. **Source & Evidence Layer (`research/source_register/`):** Primary text passages, critical editions, translations, IMD PAC data, and W3C PROV-DM evidence assertions.
2. **Profile Registry (`src/beyond_panchanga/profiles/`, `data/profiles/`):** Immutable versioned JSON/YAML profile specifications with typed units, sexagesimal/rational source representations, explicit `documented | inferred | experimental_assumption | unresolved | disputed` status, and compatibility graphs.
3. **Engine Layer (`src/beyond_panchanga/astronomy/`, `time/`, `coordinates/`):** Independent execution backends (`siddhanta_exact`, `skyfield_de440s`, `astronomy_engine_vsop`) exposing capability matrices (`supported`, `unsupported`, `unknown`).
4. **Event & Calendar Layers (`src/beyond_panchanga/events/`, `calendar/`):** Strictly separated astronomical event solving (unwrapped phase root-finding with Brent diagnostics) and profile-specific critical-instant civil day / lunar month assignments.
5. **Verification, Attribution & Uncertainty (`verification/`, `attribution/`, `uncertainty/`):** Hybrid golden/property/metamorphic/differential/fault-injection testing, compatibility-constrained graph/path discrepancy attribution, and non-conflated GUM/interval/scenario sensitivity analysis.
6. **Research Workbench UI (`frontend/`):** 12-route analytical workbench tracing every table, chart, and claim back to immutable run manifests and source evidence.

## Quickstart

```bash
# 1. Sync pinned Python 3.12 environment
uv sync --python 3.12

# 2. Acquire and SHA-256 verify JPL de440s.bsp and IMD Rashtriya Panchang 1948 SE pages
uv run python scripts/acquire_references.py
uv run python scripts/parse_imd_golden.py

# 3. Run unit, property, metamorphic, golden, differential, and paper-integrity tests
uv run pytest

# 4. Run reproducible experiment suite E1-E7 (generates results/raw, results/processed, tables, figures)
uv run python scripts/run_all_experiments.py

# 5. Regenerate Paper-as-Code macros & supplementary LaTeX tables and run AST mutation sweep
uv run python scripts/build_paper_numbers.py
uv run python scripts/run_ast_mutation.py

# 6. Start API backend + Research Workbench UI
uv run uvicorn beyond_panchanga.api.app:app --reload --port 8000
cd frontend && npm install && npm run dev
```

## Governance, Provenance & Cross-Platform CI

- **Source Audit & Blinding Protocol:** Parameter-by-parameter critical-edition groundings reside in `docs/source_audit.csv` and external blinding instructions reside in `data/benchmark/annotator_protocol_v1.md` (pending external domain scholar / annotator review without fabricated human kappa numbers).
- **EOP & Time Scale Pinning:** USNO Bulletin A `finals2000A.all` and its SHA-256 summary (`data/eop/dut1_window.json`, generated via `scripts/extract_dut1.py`) pin `TT`, `UTC`, `UT1`, and `DUT1` across the 365-day Saka 1948 window.
- **License & Citation Governance:** Full dependency license audit via `pip-licenses` lives in `docs/licences.md` (confirming zero GPL/AGPL Python runtime dependencies); citation metadata resides in `CITATION.cff`; Linux/macOS/Windows verification workflow is defined in `.github/workflows/repro.yml`; claim-to-evidence bindings reside in `docs/claims_ledger.csv`.

## Licensing, Third-Party Ephemerides & Archival Availability

- **Framework Source Code & Profiles (`src/`, `frontend/`, `data/profiles/`, `tests/`):** MIT License. External GPL/AGPL repositories (`VedicDateTime`, `webresh/drik-panchanga`, `surendrajat/panchang`, `jyotisham/jyotisha` via `pyswisseph`) were audited strictly for documentation and capability matrices; zero GPL/AGPL or Swiss Ephemeris source code is copied or linked into `src/beyond_panchanga/`.
- **Third-Party Reference Artifacts (Excluded from MIT Grant):**
  - NASA/NAIF JPL DE440s SPK ephemeris kernel (`data/ephemerides/de440s.bsp`, acquired separately via `scripts/acquire_references.py` with SHA-256 verification) remains governed by NASA/JPL open ephemeris redistribution terms.
  - India Meteorological Department (IMD) *Rashtriya Panchang 1948 SE* web tables (`© Government of India`) are archived solely for reproducible non-commercial scholarly verification with provenance URLs and manifest hashes.
