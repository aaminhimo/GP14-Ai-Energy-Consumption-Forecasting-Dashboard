"""Simulated live replay: one reading at a time, with a prediction (FR-12, FR-13)."""
from dataclasses import asdict
from datetime import datetime

import pandas as pd
from sqlalchemy import func, inspect, select, update
from sqlalchemy.orm import Session

from src.backend.app import config
from src.backend.app.models import Measurement, ReplaySession
from src.backend.app.services import alert_service, prediction_service
from src.backend.app.services.measurement_service import NoData
from src.ml.features import WARMUP_ROWS


class UnknownSession(Exception):
    pass


class SessionConflict(Exception):
    """The request does not fit the current status or position of the session."""


def _find(session: Session, replay_id: int) -> ReplaySession:
    # Read the row again: another request may have changed it.
    replay = session.get(ReplaySession, replay_id, populate_existing=True)
    if replay is None:
        raise UnknownSession()
    return replay


def _start_limits(session: Session) -> tuple[datetime, datetime]:
    """Earliest start, which leaves six readings for the first prediction, and the last reading."""
    if not inspect(session.get_bind()).has_table(Measurement.__tablename__):
        raise NoData()
    first = session.scalars(
        select(Measurement.timestamp).order_by(Measurement.timestamp).limit(WARMUP_ROWS + 1)
    ).all()
    if len(first) <= WARMUP_ROWS:
        raise NoData()
    return first[WARMUP_ROWS - 1], session.scalar(select(func.max(Measurement.timestamp)))


def start(session: Session, start_ts: datetime, speed: int, threshold_wh: float | None) -> int:
    if start_ts.tzinfo:
        raise ValueError("use a start time without a time zone")
    earliest, last = _start_limits(session)
    if not earliest <= start_ts < last:
        raise ValueError(f"start time must be from {earliest} and before {last}")
    prediction_service.get_model_version()  # raises an error if no model is available
    replay = ReplaySession(
        start_ts=start_ts, cursor_ts=start_ts, speed=speed, status="running",
        threshold_wh=config.ALERT_THRESHOLD_WH if threshold_wh is None else threshold_wh,
    )
    session.add(replay)
    session.commit()
    return replay.id


def change_status(session: Session, replay_id: int, status: str) -> str:
    """Pause, resume or stop. A finished session cannot be started again."""
    changed = session.execute(
        update(ReplaySession)
        .where(ReplaySession.id == replay_id, ReplaySession.status != "finished")
        .values(status=status)
    )
    session.commit()
    if not changed.rowcount and (_find(session, replay_id).status, status) != ("finished", "finished"):
        raise SessionConflict("the replay is finished")
    return status


def _advance(session: Session, replay: ReplaySession, **values) -> None:
    """Change the session only if no other request has moved, paused or stopped it."""
    changed = session.execute(
        update(ReplaySession)
        .where(
            ReplaySession.id == replay.id,
            ReplaySession.cursor_ts == replay.cursor_ts,
            ReplaySession.status == "running",
        )
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    if not changed.rowcount:
        raise SessionConflict("another request has already changed this replay")


def next_reading(session: Session, replay_id: int) -> dict:
    """Return the reading after the position. Its prediction and the new position are stored together."""
    replay = _find(session, replay_id)
    if replay.status != "running":
        raise SessionConflict(f"the replay is {replay.status}")

    columns = select(*Measurement.__table__.columns)
    reading = session.execute(
        columns.where(Measurement.timestamp > replay.cursor_ts).order_by(Measurement.timestamp).limit(1)
    ).mappings().first()
    if reading is None:
        _advance(session, replay, status="finished")
        session.commit()
        return {"finished": True}

    earlier = session.execute(
        columns.where(Measurement.timestamp < reading["timestamp"])
        .order_by(Measurement.timestamp.desc()).limit(WARMUP_ROWS)
    ).mappings()
    frame = pd.DataFrame([dict(row) for row in (*earlier, reading)])
    prediction = prediction_service.predict_next_step_batch(frame)[0]
    alert = alert_service.evaluate(
        reading["appliances_wh"], prediction.predicted_wh, replay.threshold_wh)

    _advance(session, replay, cursor_ts=reading["timestamp"])
    [stored] = prediction_service.save_predictions(session, [prediction], "replay")
    if alert:  # stored with the prediction and position, so one reading creates one alert
        alert_service.save_alert(session, alert, replay.id, stored.id, reading["timestamp"])
    session.commit()
    return {
        "finished": False,
        "reading": {"ts": reading["timestamp"], "appliances_wh": reading["appliances_wh"]},
        "predicted_wh": prediction.predicted_wh,
        "alert": asdict(alert) if alert else None,
    }
