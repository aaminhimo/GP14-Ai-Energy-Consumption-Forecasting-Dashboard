"""Download the UCI dataset into data/raw/ (FR-01)."""
import io
import urllib.request
import zipfile
from pathlib import Path

from src.backend.app import config

CSV_NAME = "energydata_complete.csv"


class DatasetDownloader:
    def __init__(self, dataset_url: str | None = None, raw_dir: Path | None = None):
        self.dataset_url = dataset_url or config.DATASET_URL
        self.raw_dir = Path(raw_dir or config.RAW_DIR)

    def download(self) -> Path:
        """Return the CSV path, downloading only if the file is missing."""
        target = self.raw_dir / CSV_NAME
        if target.exists():
            return target
        with urllib.request.urlopen(self.dataset_url, timeout=60) as response:
            payload = response.read()
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            content = archive.read(CSV_NAME)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        partial.write_bytes(content)
        partial.replace(target)
        return target


if __name__ == "__main__":
    print(f"Dataset ready: {DatasetDownloader().download()}")
