"""Paths and settings. Environment variables override the defaults."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'energy.db').as_posix()}")
DATASET_URL = os.getenv(
    "DATASET_URL",
    "https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip",
)
ALERT_THRESHOLD_WH = float(os.getenv("ALERT_THRESHOLD_WH", "400"))
