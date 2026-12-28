"""Shared inference and persistence for what-if, comparison and replay."""
from dataclasses import dataclass
from datetime import datetime
import logging
from math import isfinite
from numbers import Integral

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.backend.app.models import Measurement, Prediction
from src.backend.app.schemas import PredictionRequest
from src.ml.features import CONDITION_COLUMNS, TARGET, WARMUP_ROWS
from src.ml.model_store import ModelUnavailableError, ModelBundle, model_store
from src.ml.run_records import ModelRun
from src.ml.train import prepare_features
from src.ml.training import predict_wh

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PredictionResult:
    measurement_id: int | None
    timestamp: datetime
    mode: str
    predicted_wh: float
    input_features: dict
    model_version: str
    model_run_version: str


def get_model_version() -> str:
    return model_store.get_model_version()


def get_model_run_version(mode="next_step") -> str:
    return model_store.get_model_run_version(mode)


def _infer(bundle: ModelBundle, mode: str, features: pd.DataFrame):
    X = features.loc[:, list(bundle.feature_names[mode])]
    if not np.isfinite(X.to_numpy(dtype=float)).all():
        raise ValueError("prediction features must be finite")
    try:
        predicted = predict_wh(bundle.models[mode], X)
        if predicted.shape != (len(X),) or not np.isfinite(predicted).all():
            raise ValueError("model returned invalid predictions")
        return X, predicted
    except Exception as error:
        logger.warning("Inference failed for %s: %s", mode, error)
        raise ModelUnavailableError("model unavailable for inference") from error


def _result(bundle, mode, timestamp, measurement_id, features, prediction):
    # Include timing and exactly the supplied model feature values, not y.
    inputs = {name: float(value) for name, value in features.items()}
    inputs["timestamp"] = timestamp.isoformat()
    return PredictionResult(
        measurement_id, timestamp, mode, float(prediction), inputs,
        bundle.version, bundle.model_run_versions[mode],
    )


def predict_what_if(timestamp, conditions) -> PredictionResult:
    """A pure prediction operation: no database writes."""
    request = PredictionRequest.model_validate({"timestamp": timestamp, "conditions": conditions})
    bundle = model_store.get_bundle()
    frame = pd.DataFrame([{"timestamp": request.timestamp, **request.conditions.model_dump()}])
    features, _ = prepare_features(frame, "what_if")
    X, predicted = _infer(bundle, "what_if", features)
    return _result(bundle, "what_if", request.timestamp, None, X.iloc[0], predicted[0])


def _validated_measurements(frame):
    if not isinstance(frame, pd.DataFrame):
        raise ValueError("next_step requires a pandas DataFrame")
    required = ["id", "timestamp", TARGET, *CONDITION_COLUMNS]
    if not frame.columns.is_unique:
        raise ValueError("duplicate input columns")
    missing = [name for name in required if name not in frame.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    if len(frame) <= WARMUP_ROWS:
        raise ValueError(f"next_step needs at least {WARMUP_ROWS + 1} readings")
    data = frame[required].copy()
    if not all(isinstance(value, Integral) and not isinstance(value, (bool, np.bool_))
               and value > 0 for value in data["id"]):
        raise ValueError("measurement IDs must be positive integers")
    if data["id"].duplicated().any():
        raise ValueError("measurement IDs must be unique")
    try:
        if not data["timestamp"].map(
            lambda value: isinstance(value, (str, datetime, np.datetime64))
        ).all():
            raise ValueError("expected datetime timestamps")
        data["timestamp"] = pd.to_datetime(data["timestamp"], errors="raise")
        if data["timestamp"].isna().any() or data["timestamp"].dt.tz is not None:
            raise ValueError("timestamps must be valid and timezone-naive")
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("timestamps must be valid and timezone-naive") from error
    data = data.sort_values("timestamp").reset_index(drop=True)
    if data["timestamp"].duplicated().any():
        raise ValueError("timestamps must be unique")
    if (data["timestamp"].diff().dropna() != pd.Timedelta(minutes=10)).any():
        raise ValueError("next_step needs consecutive 10-minute readings")
    numeric = [TARGET, *CONDITION_COLUMNS]
    if any(not pd.api.types.is_numeric_dtype(data[name])
           or pd.api.types.is_bool_dtype(data[name])
           or pd.api.types.is_complex_dtype(data[name]) for name in numeric):
        raise ValueError("measurement values must be numeric")
    if not np.isfinite(data[numeric].to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("measurement values must be finite")
    if (data[[TARGET, "lights_wh"]] < 0).any().any():
        raise ValueError("energy measurements cannot be negative")
    return data


def predict_next_step_batch(frame: pd.DataFrame) -> list[PredictionResult]:
    """Return chronologically aligned predictions after six context readings.

    The caller supplies the six actual preceding measurements. Current
    appliance energy is never an input for its own prediction. The saved
    condition timing controls whether current or previous conditions are used.
    """
    bundle = model_store.get_bundle()
    data = _validated_measurements(frame)
    features, _ = prepare_features(data, "next_step", bundle.next_step_conditions)
    X, predicted = _infer(bundle, "next_step", features)
    results = []
    for (index, row), value in zip(X.iterrows(), predicted):
        reading = data.loc[index]
        results.append(_result(
            bundle, "next_step", reading["timestamp"].to_pydatetime(),
            int(reading["id"]), row, value,
        ))
    return results


def save_predictions(
    session: Session, predictions: list[PredictionResult], source: str,
) -> list[Prediction]:
    """Validate references, store in one transaction and return flushed rows.

    The caller commits or rolls back; comparison/replay can combine these
    records with other writes. Never resolve a prediction to a different run.
    """
    if source not in ("whatif", "compare", "replay"):
        raise ValueError("invalid prediction source")
    items = list(predictions)
    mode = "what_if" if source == "whatif" else "next_step"
    for item in items:
        if item.mode != mode or (item.measurement_id is None) != (mode == "what_if"):
            raise ValueError("prediction mode and measurement must match source")
        if item.model_run_version != f"{item.model_version}-{mode}":
            raise ValueError("prediction version does not match mode")
        if not isfinite(item.predicted_wh) or item.predicted_wh < 0:
            raise ValueError("prediction must be finite and nonnegative")
    if not items:
        return []

    versions = {item.model_run_version for item in items}
    runs = {row.version: row.id for row in session.scalars(
        select(ModelRun).where(ModelRun.version.in_(versions))
    )}
    if versions - runs.keys():
        raise ModelUnavailableError("model unavailable: matching model-run record missing")

    # Verify real measurement references even if SQLite FK enforcement is off.
    ids = sorted({item.measurement_id for item in items if item.measurement_id is not None})
    timestamps = {}
    for start in range(0, len(ids), 500):
        timestamps.update({row.id: row.timestamp for row in session.execute(
            select(Measurement.id, Measurement.timestamp).where(
                Measurement.id.in_(ids[start:start + 500])
            )
        )})
    for item in items:
        if item.measurement_id is not None and timestamps.get(item.measurement_id) != item.timestamp:
            raise ValueError("prediction does not match a stored measurement ID and timestamp")

    records = [
        Prediction(
            measurement_id=item.measurement_id,
            model_run_id=runs[item.model_run_version],
            source=source,
            input_features=dict(item.input_features),
            predicted_wh=item.predicted_wh,
        ) for item in items
    ]
    session.add_all(records)
    session.flush()
    return records


def _record(prediction, run_version):
    suffix = "-what_if" if prediction.source == "whatif" else "-next_step"
    return {
        "id": prediction.id,
        "measurement_id": prediction.measurement_id,
        "model_run_id": prediction.model_run_id,
        "model_run_version": run_version,
        "model_version": run_version.removesuffix(suffix),
        "source": prediction.source,
        "input_features": prediction.input_features,
        "predicted_wh": prediction.predicted_wh,
        "created_at": prediction.created_at,
    }


def list_predictions(session: Session, limit: int = 100, offset: int = 0):
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError("invalid pagination")
    query = (
        select(Prediction, ModelRun.version)
        .join(ModelRun, Prediction.model_run_id == ModelRun.id)
        .order_by(Prediction.id.desc()).offset(offset).limit(limit)
    )
    return [_record(prediction, version) for prediction, version in session.execute(query)]


def get_prediction(session: Session, prediction_id: int):
    query = (
        select(Prediction, ModelRun.version)
        .join(ModelRun, Prediction.model_run_id == ModelRun.id)
        .where(Prediction.id == prediction_id)
    )
    result = session.execute(query).one_or_none()
    return None if result is None else _record(*result)
