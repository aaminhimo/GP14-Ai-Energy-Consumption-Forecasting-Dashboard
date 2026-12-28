"""Match actual and predicted energy and calculate the error values (FR-09, FR-10)."""
from datetime import datetime
import json
import logging
from threading import Lock

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.backend.app.models import Measurement, Prediction
from src.backend.app.services import measurement_service, prediction_service
from src.ml.features import WARMUP_ROWS
from src.ml.model_store import MODEL_PATH
from src.ml.run_records import ModelRun
from src.ml.training import scores

logger = logging.getLogger(__name__)
METRICS_PATH = MODEL_PATH.with_name("metrics.json")
# Two requests at the same time must not store the same predictions twice.
_storing = Lock()


def calculate_metrics(actual: list[float], predicted: list[float]) -> dict:
    """MAE, RMSE and R². R² is None when its formula would divide by zero."""
    if not actual:
        return {"mae": None, "rmse": None, "r2": None}
    if len(set(actual)) == 1:  # one reading, or all readings equal
        errors = scores(actual * 2, predicted * 2)  # repeating the readings keeps MAE and RMSE
        return {**errors, "r2": None}
    return scores(actual, predicted)


def unseen_data_start(model_version: str) -> datetime | None:
    """First reading the model did not learn from, or None if it is not known."""
    try:
        report = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        if report["version"] != model_version:
            raise ValueError("metrics.json belongs to another model version")
        return datetime.fromisoformat(report["chronological_periods"]["test"][0])
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        logger.warning("Training period unknown: %s", error)
        return None


def _comparable(session: Session, start: datetime, end: datetime) -> list[dict]:
    """Readings in the period, without the first six of the dataset."""
    rows = measurement_service.fetch(session, start, end, ["id", "appliances_wh"])
    warmup = session.scalars(
        select(Measurement.timestamp).order_by(Measurement.timestamp).limit(WARMUP_ROWS)
    ).all()
    return [row for row in rows if row["timestamp"] > warmup[-1]]


def _stored(session: Session, start: datetime, end: datetime) -> dict[int, float]:
    """Predictions already stored by the comparison for the current model."""
    query = (
        select(Prediction.measurement_id, Prediction.predicted_wh)
        .join(ModelRun, Prediction.model_run_id == ModelRun.id)
        .join(Measurement, Prediction.measurement_id == Measurement.id)
        .where(
            Prediction.source == "compare",
            ModelRun.version == prediction_service.get_model_run_version(),
            Measurement.timestamp.between(start, end),
        )
    )
    return dict(session.execute(query).tuples().all())


def _predict_and_store(session: Session, missing: list[dict]) -> dict[int, float]:
    """Predict the missing readings in one call and store them."""
    first, last = missing[0]["timestamp"], missing[-1]["timestamp"]
    context_start = session.scalars(
        select(Measurement.timestamp).where(Measurement.timestamp < first)
        .order_by(Measurement.timestamp.desc()).limit(WARMUP_ROWS)
    ).all()[-1]
    readings = [dict(row) for row in session.execute(
        select(*Measurement.__table__.columns)
        .where(Measurement.timestamp.between(context_start, last))
        .order_by(Measurement.timestamp)
    ).mappings()]
    wanted = {row["id"] for row in missing}
    predictions = [
        item for item in prediction_service.predict_next_step_batch(pd.DataFrame(readings))
        if item.measurement_id in wanted
    ]
    prediction_service.save_predictions(session, predictions, "compare")
    session.commit()
    return {item.measurement_id: item.predicted_wh for item in predictions}


def compare(session: Session, start: datetime, end: datetime) -> dict:
    rows = _comparable(session, start, end)
    model_version = prediction_service.get_model_version()
    predicted = {}
    if rows:
        with _storing:
            predicted = _stored(session, start, end)
            missing = [row for row in rows if row["id"] not in predicted]
            if missing:
                predicted.update(_predict_and_store(session, missing))

    points = [
        {
            "timestamp": row["timestamp"],
            "actual_wh": row["appliances_wh"],
            "predicted_wh": predicted[row["id"]],
        }
        for row in rows
    ]
    test_start = unseen_data_start(model_version)
    chart = measurement_service.downsample(points)
    return {
        "count": len(points),
        "downsampled": len(chart) < len(points),
        "model_version": model_version,
        "includes_training_data": (
            None if test_start is None else bool(rows) and rows[0]["timestamp"] < test_start
        ),
        "metrics": calculate_metrics(
            [point["actual_wh"] for point in points],
            [point["predicted_wh"] for point in points],
        ),
        "points": chart,
    }
