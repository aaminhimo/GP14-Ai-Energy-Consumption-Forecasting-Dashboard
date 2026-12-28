"""Replay API with a small database and model (FR-08, FR-12, FR-13, FR-14, NFR-03)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LinearRegression
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.app.models import Measurement, Prediction, ReplaySession
from src.backend.app.services import prediction_service, replay_service
from src.ml.features import CONDITION_COLUMNS, MODES, TARGET, feature_names
from src.ml.model_store import model_store
from src.ml.run_records import ModelRun

FIRST = datetime(2016, 5, 1)
READINGS = 20
VERSION = "v-replay-test"


def at(index):
    return FIRST + timedelta(minutes=10 * index)


def energy(index):
    return 100 + 10 * index


@pytest.fixture
def engine(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{(tmp_path / 'replay.db').as_posix()}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(app_module.measurements, "get_engine", lambda: engine)
    monkeypatch.setattr(app_module, "MODEL_PATH", tmp_path / "energy_model.joblib")
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine, tmp_path):
    """Energy rises by 10 Wh each reading, and the model predicts the previous reading plus 5."""
    names = {mode: feature_names(mode) for mode in MODES}
    models = {}
    for mode, columns in names.items():
        X = pd.DataFrame(np.random.default_rng(5).normal(size=(200, len(columns))), columns=columns)
        models[mode] = LinearRegression().fit(X, X["lag_1" if mode == "next_step" else "t1"] + 5)
    joblib.dump({
        "version": VERSION, "target": TARGET, "next_step_conditions": "current",
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"{VERSION}-{mode}" for mode in MODES},
    }, tmp_path / "energy_model.joblib")
    with Session(engine) as session:
        session.add_all([ModelRun(
            version=f"{VERSION}-{mode}", algorithm="linear_regression", trained_at=FIRST,
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test",
        ) for mode in MODES])
        session.add_all([Measurement(
            timestamp=at(i), appliances_wh=energy(i),
            **{name: 10 if name == "lights_wh" else 20.0 for name in CONDITION_COLUMNS},
        ) for i in range(READINGS)])
        session.commit()
    with TestClient(app_module.app) as client:
        yield client


def start(client, index=8, **values):
    response = client.post("/api/replay", json={"start_ts": at(index).isoformat(), **values})
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def step(client, replay):
    return client.get(f"/api/replay/{replay}/next")


def set_status(client, replay, status):
    return client.patch(f"/api/replay/{replay}", json={"status": status})


def saved(engine, replay):
    with Session(engine) as session:
        row = session.get(ReplaySession, replay)
        return row.cursor_ts, row.status


def predictions(engine):
    with Session(engine) as session:
        return session.scalars(select(Prediction).order_by(Prediction.id)).all()


def test_readings_come_in_order_after_the_start(client):
    replay = start(client)
    readings = [step(client, replay).json()["reading"] for _ in range(3)]
    assert readings == [
        {"ts": at(i).isoformat(), "appliances_wh": energy(i)} for i in (9, 10, 11)]


def test_start_between_two_readings(client):
    response = client.post("/api/replay", json={"start_ts": (at(8) + timedelta(minutes=3)).isoformat()})
    assert step(client, response.json()["session_id"]).json()["reading"]["ts"] == at(9).isoformat()


def test_default_and_chosen_settings(client, engine):
    first, second = start(client), start(client, speed=600, threshold_wh=250.5)
    with Session(engine) as session:
        rows = [session.get(ReplaySession, i) for i in (first, second)]
        assert [(r.speed, r.threshold_wh, r.status) for r in rows] == [
            (60, 400, "running"), (600, 250.5, "running")]


def test_prediction_is_returned_and_stored(client, engine):
    replay = start(client)
    body = step(client, replay).json()
    assert set(body) == {"finished", "reading", "predicted_wh", "alert"}
    assert body["finished"] is False
    assert body["predicted_wh"] == pytest.approx(energy(8) + 5)
    with Session(engine) as session:
        frame = pd.DataFrame([dict(row) for row in session.execute(
            select(*Measurement.__table__.columns).where(Measurement.timestamp.between(at(3), at(9)))
        ).mappings()])
    assert body["predicted_wh"] == prediction_service.predict_next_step_batch(frame)[0].predicted_wh
    [stored] = predictions(engine)
    assert (stored.source, stored.measurement_id) == ("replay", int(frame["id"].iloc[-1]))
    assert stored.predicted_wh == body["predicted_wh"]


def test_pause_and_resume(client):
    replay = start(client)
    step(client, replay)
    assert set_status(client, replay, "paused").json() == {"session_id": replay, "status": "paused"}
    assert set_status(client, replay, "paused").status_code == 200  # no change
    assert step(client, replay).status_code == 409
    assert set_status(client, replay, "running").json()["status"] == "running"
    assert step(client, replay).json()["reading"]["ts"] == at(10).isoformat()


@pytest.mark.parametrize("before", ["running", "paused"])
def test_stopped_replay_cannot_continue(client, before):
    replay = start(client)
    set_status(client, replay, before)
    assert set_status(client, replay, "finished").status_code == 200
    assert step(client, replay).status_code == 409
    assert set_status(client, replay, "running").status_code == 409
    assert set_status(client, replay, "paused").status_code == 409
    assert set_status(client, replay, "finished").status_code == 200  # no change


def test_end_of_the_data(client, engine):
    replay = start(client, READINGS - 2)
    assert step(client, replay).json()["reading"]["ts"] == at(READINGS - 1).isoformat()
    assert step(client, replay).json() == {"finished": True}
    assert saved(engine, replay) == (at(READINGS - 1), "finished")
    assert step(client, replay).status_code == 409
    assert len(predictions(engine)) == 1


@pytest.mark.parametrize("threshold, alert", [
    (189, {"kind": "actual", "value_wh": 190, "threshold_wh": 189}),
    (190, None),  # equal to the actual value
    (191, None),
])
def test_alert_only_above_the_threshold(client, threshold, alert):
    replay = start(client, threshold_wh=threshold)
    body = step(client, replay).json()
    assert body["reading"]["appliances_wh"] == 190
    assert body["alert"] == alert


def test_alert_for_the_predicted_value(client, engine):
    with Session(engine) as session:  # an actual value below the prediction of 185
        session.scalars(select(Measurement).where(Measurement.timestamp == at(9))).one().appliances_wh = 50
        session.commit()
    body = step(client, start(client, threshold_wh=180)).json()
    assert body["alert"] == {
        "kind": "predicted", "value_wh": pytest.approx(185), "threshold_wh": 180}


def test_position_does_not_move_when_storing_fails(client, engine, monkeypatch):
    replay = start(client)
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OperationalError("insert", {}, Exception("disk full"))
        patch.setattr(replay_service.prediction_service, "save_predictions", fail)
        assert step(client, replay).status_code == 503
    assert saved(engine, replay) == (at(8), "running")
    assert predictions(engine) == []
    assert step(client, replay).json()["reading"]["ts"] == at(9).isoformat()


def between_read_and_store(monkeypatch, action):
    """Run another request after a reading is chosen, but before it is stored."""
    original = prediction_service.predict_next_step_batch
    waiting = [action]

    def predict(frame):
        if waiting:
            waiting.pop()()
        return original(frame)
    monkeypatch.setattr(replay_service.prediction_service, "predict_next_step_batch", predict)


def test_two_requests_for_the_same_position(client, engine, monkeypatch):
    replay = start(client)
    other = []
    between_read_and_store(monkeypatch, lambda: other.append(step(client, replay)))
    assert step(client, replay).status_code == 409
    assert other[0].json()["reading"]["ts"] == at(9).isoformat()
    assert len(predictions(engine)) == 1
    assert step(client, replay).json()["reading"]["ts"] == at(10).isoformat()


def test_pause_during_a_request(client, engine, monkeypatch):
    replay = start(client)
    between_read_and_store(monkeypatch, lambda: set_status(client, replay, "paused"))
    assert step(client, replay).status_code == 409
    assert saved(engine, replay) == (at(8), "paused")
    assert predictions(engine) == []


def test_many_requests_never_repeat_a_reading(client, engine):
    replay = start(client)
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: step(client, replay), range(8)))
    assert {answer.status_code for answer in answers} <= {200, 409}
    times = [a.json()["reading"]["ts"] for a in answers if a.status_code == 200]
    assert sorted(times) == [at(9 + i).isoformat() for i in range(len(times))]
    assert len(predictions(engine)) == len(times) >= 1


def test_two_replays_are_independent(client):
    first, second = start(client), start(client, 12)
    step(client, first)
    set_status(client, first, "finished")
    assert step(client, second).json()["reading"]["ts"] == at(13).isoformat()


def test_earliest_and_latest_start(client):
    assert step(client, start(client, 5)).json()["reading"]["ts"] == at(6).isoformat()
    assert step(client, start(client, READINGS - 2)).json()["finished"] is False


@pytest.mark.parametrize("change", [
    {"start_ts": at(4).isoformat()},
    {"start_ts": at(READINGS - 1).isoformat()},
    {"start_ts": at(8).isoformat() + "Z"},
    {"start_ts": "yesterday"},
    {"start_ts": None},
    {"speed": 0}, {"speed": 601}, {"speed": 1.5}, {"speed": "60"},
    {"threshold_wh": 0}, {"threshold_wh": -1}, {"threshold_wh": "400"},
    {"unknown": 1},
])
def test_invalid_start(client, engine, change):
    response = client.post("/api/replay", json={"start_ts": at(8).isoformat(), **change})
    assert response.status_code == 422
    assert response.json()["detail"]
    with Session(engine) as session:
        assert session.scalars(select(ReplaySession)).all() == []


@pytest.mark.parametrize("number", ["NaN", "Infinity"])
def test_threshold_that_is_not_a_number(client, number):
    response = client.post(
        "/api/replay", content=f'{{"start_ts": "{at(8).isoformat()}", "threshold_wh": {number}}}',
        headers={"Content-Type": "application/json"})
    assert response.status_code == 422


@pytest.mark.parametrize("body", [{}, {"status": "stopped"}, {"status": None}])
def test_invalid_status(client, body):
    assert client.patch(f"/api/replay/{start(client)}", json=body).status_code == 422


def test_unknown_session(client):
    assert step(client, 999).status_code == 404
    assert set_status(client, 999, "paused").status_code == 404
    assert set_status(client, 999, "finished").status_code == 404


def test_no_data(engine):
    with TestClient(app_module.app) as client:
        response = client.post("/api/replay", json={"start_ts": at(8).isoformat()})
    assert response.status_code == 503
    assert response.json()["detail"].startswith("no data")


def test_no_model(client, engine):
    replay = start(client)
    model_store.clear()
    response = client.post("/api/replay", json={"start_ts": at(8).isoformat()})
    assert response.status_code == 503
    assert response.json()["detail"].startswith("model unavailable")
    assert step(client, replay).status_code == 503
    assert saved(engine, replay) == (at(8), "running")
