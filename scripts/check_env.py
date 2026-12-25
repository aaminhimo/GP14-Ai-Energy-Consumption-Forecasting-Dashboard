"""Check that this computer can run the project (v0.1.0)."""
import platform
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "raw" / "energydata_complete.csv"


def main() -> int:
    ok = sys.version_info >= (3, 11)
    print(f"Python {platform.python_version()} {'OK' if ok else 'TOO OLD (need 3.11+)'}")
    for line in (ROOT / "requirements.txt").read_text().split():
        name = line.split("==")[0].split("[")[0]
        try:
            print(f"{name} {metadata.version(name)} OK")
        except metadata.PackageNotFoundError:
            print(f"{name} MISSING")
            ok = False
    found = DATASET.exists()
    print(f"Dataset {DATASET} {'OK' if found else 'MISSING'}")
    return 0 if ok and found else 1


if __name__ == "__main__":
    sys.exit(main())
