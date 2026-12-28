"""Comparison API with a small database and model (FR-08, FR-09, FR-10, NFR-03)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LinearRegression
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.app.models import Measurement, Prediction
from src.backend.app.services import comparison_service, measurement_service
from src.ml.features import CONDITION_COLUMNS, MODES, TARGET, feature_names
from src.ml.model_store import model_store
from src.ml.run_records import ModelRun

FIRST = datetime(2016, 5, 1)
READINGS = 30
UNSEEN = datetime(2016, 5, 1, 3)


def at(index):
    return FIRST + timedelta(minutes=10 * index)


def install_model(engine, folder, version, extra):
    """A model that predicts the previous reading plus a fixed amount."""
    names = {mode: feature_names(mode) for mode in MODES}
    models = {}
    for mode, columns in names.items():
        X = pd.DataFrame(np.random.default_rng(7).normal(size=(200, len(columns))), columns=columns)
        models[mode] = LinearRegression().fit(X, X["lag_1" if mode == "next_step" else "t1"] + extra)
    joblib.dump({
        "version": version, "target": TARGET, "next_step_conditions": "current",
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"{version}-{mode}" for mode in MODES},
    }, folder / "energy_model.joblib")
    (folder / "metrics.json").write_text(json.dumps({
        "version": version, "chronological_periods": {"test": [str(UNSEEN), str(at(READINGS))]},
    }), encoding="utf-8")
    with Session(engine) as session:
        session.add_all([ModelRun(
            version=f"{version}-{mode}", algorithm="linear_regression", trained_at=FIRST,
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test",
        ) for mode in MODES])
        session.commit()


@pytest.fixture
def engine(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{(tmp_path / 'compare.db').as_posix()}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(app_module.measurements, "get_engine", lambda: engine)
    monkeypatch.setattr(app_module, "MODEL_PATH", tmp_path / "energy_model.joblib")
    monkeypatch.setattr(comparison_service, "METRICS_PATH", tmp_path / "metrics.json")
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine, tmp_path):
    with Session(engine) as session:
        session.add_all([Measurement(
            timestamp=at(i), appliances_wh=50 + 10 * (i % 4),
            **{name: 10 if name == "lights_wh" else 20.0 for name in CONDITION_COLUMNS},
        ) for i in range(READINGS)])
        session.commit()
    install_model(engine, tmp_path, "v-one", extra=5)
    with TestClient(app_module.app) as client:
        yield client


def ask(client, first, last):
    return client.get("/api/compare", params={"start": at(first).isoformat(), "end": at(last).isoformat()})


def stored(engine):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(Prediction))


def test_actual_predicted_and_metrics(client):
    body = ask(client, 20, 27).json()
    assert (body["count"], body["downsampled"], body["model_version"]) == (8, False, "v-one")
    actual = [50 + 10 * (i % 4) for i in range(20, 28)]
    predicted = [55 + 10 * ((i - 1) % 4) for i in range(20, 28)]
    assert [p["timestamp"] for p in body["points"]] == [at(i).isoformat() for i in range(20, 28)]
    assert [p["actual_wh"] for p in body["points"]] == actual
    assert [p["predicted_wh"] for p in body["points"]] == pytest.approx(predicted)
    errors = np.array(actual) - np.array(predicted)
    assert body["metrics"]["mae"] == pytest.approx(np.abs(errors).mean())
    assert body["metrics"]["rmse"] == pytest.approx(np.sqrt((errors ** 2).mean()))
    assert body["metrics"]["r2"] == pytest.approx(
        1 - (errors ** 2).sum() / ((np.array(actual) - np.mean(actual)) ** 2).sum())


def test_same_request_twice_stores_nothing_new(client, engine):
    first = ask(client, 10, 15).json()
    assert stored(engine) == 6
    assert ask(client, 10, 15).json() == first
    assert stored(engine) == 6


def test_only_missing_predictions_are_stored(client, engine):
    ask(client, 10, 12)
    ask(client, 16, 18)
    body = ask(client, 8, 20).json()
    assert body["count"] == 13
    assert stored(engine) == 13
    with Session(engine) as session:
        assert set(session.scalars(select(Prediction.source))) == {"compare"}


def test_requests_at_the_same_time_store_once(client, engine):
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: ask(client, 10, 25), range(4)))
    assert [answer.status_code for answer in answers] == [200] * 4
    assert stored(engine) == 16


def test_new_model_version_makes_new_predictions(client, engine, tmp_path):
    old = ask(client, 10, 15).json()
    install_model(engine, tmp_path, "v-two", extra=9)
    assert model_store.load(tmp_path / "energy_model.joblib")
    new = ask(client, 10, 15).json()
    assert new["model_version"] == "v-two"
    assert [p["predicted_wh"] for p in new["points"]] == pytest.approx(
        [p["predicted_wh"] + 4 for p in old["points"]])
    assert stored(engine) == 12


def test_first_six_readings_are_left_out(client):
    body = ask(client, 0, 9).json()
    assert body["count"] == 4
    assert body["points"][0]["timestamp"] == at(6).isoformat()


def test_nothing_to_compare(client, engine):
    body = ask(client, 0, 5).json()
    assert (body["count"], body["points"]) == (0, [])
    assert body["metrics"] == {"mae": None, "rmse": None, "r2": None}
    assert stored(engine) == 0


def test_training_data_note(client):
    assert ask(client, 17, 20).json()["includes_training_data"] is True
    assert ask(client, 18, 20).json()["includes_training_data"] is False


def test_metrics_use_every_reading_when_downsampled(client, monkeypatch):
    full = ask(client, 6, 29).json()
    original = measurement_service.downsample
    monkeypatch.setattr(measurement_service, "downsample", lambda rows: original(rows, 5))
    small = ask(client, 6, 29).json()
    assert (small["count"], small["downsampled"], len(small["points"])) == (24, True, 5)
    assert small["metrics"] == full["metrics"]


@pytest.mark.parametrize("params", [
    {},
    {"start": "2016-05-01T00:00:00"},
    {"start": "yesterday", "end": "2016-05-01T02:00:00"},
    {"start": "2016-05-01T02:00:00", "end": "2016-05-01T01:00:00"},
    {"start": "2016-05-01T01:00:00", "end": "2016-05-01T01:00:00"},
    {"start": "2016-05-01T01:00:00Z", "end": "2016-05-01T02:00:00Z"},
    {"start": "2020-01-01T00:00:00", "end": "2020-01-02T00:00:00"},
])
def test_invalid_period(client, engine, params):
    response = client.get("/api/compare", params=params)
    assert response.status_code == 422
    assert response.json()["detail"]
    assert stored(engine) == 0


def test_no_data(engine):
    with TestClient(app_module.app) as client:
        response = ask(client, 10, 15)
    assert response.status_code == 503
    assert response.json()["detail"].startswith("no data")


def test_no_model(client, engine):
    model_store.clear()
    response = ask(client, 10, 15)
    assert response.status_code == 503
    assert response.json()["detail"].startswith("model unavailable")


def test_model_without_a_run_record(client, engine):
    with Session(engine) as session:
        session.query(ModelRun).delete()
        session.commit()
    response = ask(client, 10, 15)
    assert response.status_code == 503
    assert stored(engine) == 0
