from pathlib import Path
from beyond_panchanga.benchmark import run_e3_fault_injection
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.provenance import RunArchiveStore

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    print(run_e3_fault_injection(ROOT, ProfileRegistry(ROOT / "data/profiles"), RunArchiveStore(ROOT)))
