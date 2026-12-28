"""Alert rules and alert log (FR-14, FR-15, docs/alert_rules.md, docs/alert_log_report_design.md)."""
from datetime import datetime
import math
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.backend.app import config, models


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


def save_alert(session: Session, alert: Alert, replay_id: int, prediction_id: int,
               reading_ts: datetime) -> None:
    """Add the alert to the log. The caller commits it with the prediction."""
    session.add(models.Alert(
        replay_session_id=replay_id, prediction_id=prediction_id, reading_ts=reading_ts,
        value_wh=alert.value_wh, threshold_wh=alert.threshold_wh, kind=alert.kind,
    ))


def list_alerts(session: Session, start: datetime | None = None, end: datetime | None = None,
                limit: int | None = 100, offset: int = 0) -> tuple[int, list[models.Alert]]:
    """Number of alerts for readings in the period, and one page of them, newest reading first."""
    if any(moment is not None and moment.tzinfo for moment in (start, end)):
        raise ValueError("use timestamps without a time zone")
    if start is not None and end is not None and start >= end:
        raise ValueError("start must be before end")
    where = []
    if start is not None:
        where.append(models.Alert.reading_ts >= start)
    if end is not None:
        where.append(models.Alert.reading_ts <= end)
    count = session.scalar(select(func.count()).select_from(models.Alert).where(*where))
    rows = session.scalars(
        select(models.Alert).where(*where)
        .order_by(models.Alert.reading_ts.desc(), models.Alert.id.desc())
        .limit(limit).offset(offset)
    ).all()
    return count, rows
