"""Response time of one prediction (NFR-02). The history query is timed in test_measurements_api.py."""
from datetime import datetime
import time

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.ml.features import CONDITION_COLUMNS, MODES, TARGET, feature_names
from src.ml.run_records import ModelRun

TRAINED = datetime(2016, 5, 1)


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{(tmp_path / 'speed.db').as_posix()}")
    Base.metadata.create_all(engine)
    names = {mode: feature_names(mode) for mode in MODES}
    models = {mode: LinearRegression().fit(
        pd.DataFrame(np.random.default_rng(1).normal(size=(200, len(columns))), columns=columns),
        np.full(200, 50.0)) for mode, columns in names.items()}
    joblib.dump({
        "version": "v-speed", "target": TARGET, "next_step_conditions": "current",
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"v-speed-{mode}" for mode in MODES},
    }, tmp_path / "energy_model.joblib")
    with Session(engine) as session:
        session.add_all([ModelRun(
            version=f"v-speed-{mode}", algorithm="test", trained_at=TRAINED,
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test") for mode in MODES])
        session.commit()
    monkeypatch.setattr(app_module.measurements, "get_engine", lambda: engine)
    monkeypatch.setattr(app_module, "MODEL_PATH", tmp_path / "energy_model.joblib")
    with TestClient(app_module.app) as client:
        yield client
    engine.dispose()


def seconds(request):
    started = time.perf_counter()
    response = request()
    elapsed = time.perf_counter() - started
    assert response.status_code == 200, response.text
    return elapsed


def test_one_prediction_in_half_a_second(client):
    body = {"timestamp": "2016-05-01T12:00:00", "conditions": {name: 20.0 for name in CONDITION_COLUMNS}}
    client.post("/api/predict", json=body)  # the first request also prepares the database connection
    assert min(seconds(lambda: client.post("/api/predict", json=body)) for _ in range(3)) < 0.5
