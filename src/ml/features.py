"""Model features (FR-05, docs/ml_pipeline.md section 3).

Splitting, scaling, log transform and training are not done here.
"""
import numpy as np
import pandas as pd
from sqlalchemy import select

from src.backend.app.models import Measurement

TARGET = "appliances_wh"
CONDITION_COLUMNS = [
    c.name for c in Measurement.__table__.columns
    if c.name not in ("id", "timestamp", TARGET)
]
TIME_COLUMNS = ["hour", "weekday", "is_weekend", "hour_sin", "hour_cos"]
LAG_COLUMNS = ["lag_1", "lag_2", "lag_3", "rolling_mean_6"]
WARMUP_ROWS = 6
MODES = ("what_if", "next_step")


def feature_names(mode: str) -> list[str]:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    return CONDITION_COLUMNS + TIME_COLUMNS + (LAG_COLUMNS if mode == "next_step" else [])


def load_measurements(engine) -> pd.DataFrame:
    """All measurements in time order."""
    query = select(Measurement.__table__).order_by(Measurement.timestamp)
    with engine.connect() as connection:
        return pd.read_sql(query, connection, parse_dates=["timestamp"])


def build_features(frame: pd.DataFrame, mode: str = "what_if"):
    """Return (X, y). y is None if the frame has no target (what-if requests)."""
    names = feature_names(mode)
    required = ["timestamp", *CONDITION_COLUMNS] + ([TARGET] if mode == "next_step" else [])
    missing = [c for c in required if c not in frame.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")

    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"])
    data = data.sort_values("timestamp")

    hour = data["timestamp"].dt.hour
    data["hour"] = hour
    data["weekday"] = data["timestamp"].dt.weekday
    data["is_weekend"] = (data["weekday"] >= 5).astype(int)
    data["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    data["hour_cos"] = np.cos(2 * np.pi * hour / 24)

    if mode == "next_step":
        gaps = data["timestamp"].diff().dropna()
        if (gaps != pd.Timedelta(minutes=10)).any():
            raise ValueError("next_step needs consecutive 10-minute readings")
        past = data[TARGET].shift(1)  # never includes the current reading
        for lag in (1, 2, 3):
            data[f"lag_{lag}"] = data[TARGET].shift(lag)
        data["rolling_mean_6"] = past.rolling(WARMUP_ROWS).mean()
        data = data.iloc[WARMUP_ROWS:]

    y = data[TARGET] if TARGET in data.columns else None
    return data[names], y
