"""Execute the complete preregistered experiment suite (E1-E7) and generate paper tables & figures."""
from __future__ import annotations

import json
from pathlib import Path

from beyond_panchanga.benchmark import run_all_experiments
from beyond_panchanga.reporting import generate_all_tables_and_figures

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("Running full reproducible experiments E1-E7...")
    results = run_all_experiments(ROOT, reset_db=True)
    print("Generating 12 paper tables and 10 paper figures from raw outputs...")
    artifacts = generate_all_tables_and_figures(ROOT)
    print(f"Generated {len(artifacts['tables'])} table files and {len(artifacts['figures'])} figure files.")
    print(json.dumps(results, indent=2, default=str)[:4000])


if __name__ == "__main__":
    main()
