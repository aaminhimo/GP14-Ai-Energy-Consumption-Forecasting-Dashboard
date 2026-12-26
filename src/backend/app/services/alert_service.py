"""Alert rules (FR-14, docs/alert_rules.md)."""
import math
from dataclasses import dataclass

from src.backend.app import config


@dataclass(frozen=True)
class Alert:
    kind: str  # "actual" or "predicted"
    value_wh: float
    threshold_wh: float


def evaluate(actual_wh: float, predicted_wh: float | None = None,
             threshold_wh: float | None = None) -> Alert | None:
    """Return at most one alert for a reading; the actual value takes priority."""
    threshold = config.ALERT_THRESHOLD_WH if threshold_wh is None else threshold_wh
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("threshold_wh must be a positive number")
    for kind, value in (("actual", actual_wh), ("predicted", predicted_wh)):
        if value is not None and value > threshold:
            return Alert(kind, value, threshold)
    return None
