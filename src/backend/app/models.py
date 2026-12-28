"""ORM tables (see uml/data/erd.mmd)."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column

from src.backend.app.db import Base
# Register the existing model_runs table before creating its foreign key.
from src.ml.run_records import ModelRun


class Measurement(Base):
    """One 10-minute reading."""

    __tablename__ = "measurements"

    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(unique=True, index=True)
    appliances_wh: Mapped[int]
    lights_wh: Mapped[int]
    t1: Mapped[float]
    rh_1: Mapped[float]
    t2: Mapped[float]
    rh_2: Mapped[float]
    t3: Mapped[float]
    rh_3: Mapped[float]
    t4: Mapped[float]
    rh_4: Mapped[float]
    t5: Mapped[float]
    rh_5: Mapped[float]
    t6: Mapped[float]
    rh_6: Mapped[float]
    t7: Mapped[float]
    rh_7: Mapped[float]
    t8: Mapped[float]
    rh_8: Mapped[float]
    t9: Mapped[float]
    rh_9: Mapped[float]
    t_out: Mapped[float]
    press_mm_hg: Mapped[float]
    rh_out: Mapped[float]
    windspeed: Mapped[float]
    visibility: Mapped[float]
    tdewpoint: Mapped[float]


class Prediction(Base):
    """Stored model inference; sources and links match the ERD."""

    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("source IN ('whatif', 'compare', 'replay')", name="ck_prediction_source"),
        CheckConstraint(
            "(source = 'whatif' AND measurement_id IS NULL) OR "
            "(source IN ('compare', 'replay') AND measurement_id IS NOT NULL)",
            name="ck_prediction_measurement",
        ),
        CheckConstraint("predicted_wh >= 0", name="ck_prediction_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    measurement_id: Mapped[int | None] = mapped_column(
        ForeignKey("measurements.id"), index=True,
    )
    model_run_id: Mapped[int] = mapped_column(ForeignKey("model_runs.id"), index=True)
    source: Mapped[str]
    input_features: Mapped[dict] = mapped_column(JSON)
    predicted_wh: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )


class ReplaySession(Base):
    """One simulated live replay and its position in the data."""

    __tablename__ = "replay_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'paused', 'finished')", name="ck_replay_status"),
        CheckConstraint("speed BETWEEN 1 AND 600", name="ck_replay_speed"),
        CheckConstraint("threshold_wh > 0", name="ck_replay_threshold"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    start_ts: Mapped[datetime]
    cursor_ts: Mapped[datetime]  # the last reading returned, or start_ts
    speed: Mapped[int]
    threshold_wh: Mapped[float]
    status: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )


class Alert(Base):
    """One reading above the threshold of a replay. A prediction raises at most one alert."""

    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("kind IN ('actual', 'predicted')", name="ck_alert_kind"),
        CheckConstraint("value_wh > threshold_wh", name="ck_alert_above_threshold"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    replay_session_id: Mapped[int] = mapped_column(ForeignKey("replay_sessions.id"), index=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), unique=True)
    reading_ts: Mapped[datetime] = mapped_column(index=True)
    value_wh: Mapped[float]
    threshold_wh: Mapped[float]
    kind: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )
