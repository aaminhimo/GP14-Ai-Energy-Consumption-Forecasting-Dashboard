"""Alert log: saving during a replay and GET /api/alerts (FR-14, FR-15, NFR-03)."""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.app.models import Alert, Measurement, Prediction, ReplaySession
from src.backend.app.services import alert_service, replay_service
from src.backend.app.services.prediction_service import PredictionResult
from src.ml.features import CONDITION_COLUMNS
from src.ml.run_records import ModelRun

FIRST = datetime(2016, 5, 1)


def at(index):
    return FIRST + timedelta(minutes=10 * index)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{(tmp_path / 'alerts.db').as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(ModelRun(
            version="v-alerts-next_step", algorithm="test", trained_at=FIRST,
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test"))
        # Energy: 100 Wh, but 500 Wh for readings 10 and 12.
        session.add_all([Measurement(
            timestamp=at(i), appliances_wh=500 if i in (10, 12) else 100,
            **{name: 20.0 for name in CONDITION_COLUMNS},
        ) for i in range(16)])
        session.commit()
    monkeypatch.setattr(app_module.measurements, "get_engine", lambda: engine)
    monkeypatch.setattr(app_module, "MODEL_PATH", tmp_path / "missing.joblib")

    # The predicted value is fixed: 450 Wh for reading 11, otherwise 90 Wh.
    def predict(frame):
        reading = frame.sort_values("timestamp").iloc[-1]
        moment = reading["timestamp"].to_pydatetime()
        return [PredictionResult(
            int(reading["id"]), moment, "next_step", 450.0 if moment == at(11) else 90.0,
            {}, "v-alerts", "v-alerts-next_step")]

    monkeypatch.setattr(replay_service.prediction_service, "predict_next_step_batch", predict)
    monkeypatch.setattr(replay_service.prediction_service, "get_model_version", lambda: "v-alerts")
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine):
    with TestClient(app_module.app) as client:
        yield client


def run_replay(client, index=8, steps=5, **settings):
    replay = client.post("/api/replay", json={"start_ts": at(index).isoformat(), **settings}).json()["session_id"]
    return replay, [client.get(f"/api/replay/{replay}/next").json() for _ in range(steps)]


def log(client, **query):
    response = client.get("/api/alerts", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_empty_log(client):
    assert log(client) == {"count": 0, "alerts": []}


def test_readings_above_the_threshold_are_logged_once(client, engine):
    replay, steps = run_replay(client)  # readings 9 to 13
    body = log(client)
    assert body["count"] == 3
    assert [(a["reading_ts"], a["kind"], a["value_wh"]) for a in body["alerts"]] == [
        (at(12).isoformat(), "actual", 500), (at(11).isoformat(), "predicted", 450),
        (at(10).isoformat(), "actual", 500)]
    assert {(a["replay_session_id"], a["threshold_wh"]) for a in body["alerts"]} == {(replay, 400)}
    # The log holds what the replay page was told.
    shown = [step["alert"] for step in steps if step["alert"]]
    assert shown == [{k: a[k] for k in ("kind", "value_wh", "threshold_wh")} for a in reversed(body["alerts"])]
    with Session(engine) as session:
        for alert in session.scalars(select(Alert)):
            prediction = session.get(Prediction, alert.prediction_id)
            assert prediction.source == "replay"
            assert session.get(Measurement, prediction.measurement_id).timestamp == alert.reading_ts


def test_the_replay_threshold_is_used(client):
    run_replay(client, threshold_wh=460)
    assert {a["kind"] for a in log(client)["alerts"]} == {"actual"}
    run_replay(client, threshold_wh=600)
    assert log(client)["count"] == 2


def test_period_and_pages(client):
    run_replay(client)
    assert log(client, start=at(11).isoformat())["count"] == 2
    assert log(client, end=at(11).isoformat())["count"] == 2
    assert log(client, start=at(11).isoformat(), end=(at(11) + timedelta(minutes=5)).isoformat())["count"] == 1
    page = log(client, limit=1, offset=1)
    assert page["count"] == 3
    assert [a["reading_ts"] for a in page["alerts"]] == [at(11).isoformat()]
    assert log(client, offset=3) == {"count": 3, "alerts": []}


@pytest.mark.parametrize("query", [
    {"start": "yesterday"}, {"start": "2016-05-01T00:00:00Z"}, {"limit": 0}, {"limit": 1001}, {"offset": -1},
    {"start": "2016-05-02T00:00:00", "end": "2016-05-01T00:00:00"},
])
def test_invalid_query(client, query):
    response = client.get("/api/alerts", params=query)
    assert response.status_code == 422
    assert response.json()["detail"]


def test_nothing_is_stored_when_the_alert_cannot_be_saved(client, engine, monkeypatch):
    replay, _ = run_replay(client, index=8, steps=1)  # the next reading raises an alert
    with monkeypatch.context() as patch:
        def broken(*args):
            raise OperationalError("insert", {}, Exception("disk full"))
        patch.setattr(alert_service, "save_alert", broken)
        assert client.get(f"/api/replay/{replay}/next").status_code == 503
    with Session(engine) as session:
        assert session.get(ReplaySession, replay).cursor_ts == at(9)
        assert len(session.scalars(select(Prediction)).all()) == 1
    assert client.get(f"/api/replay/{replay}/next").json()["reading"]["ts"] == at(10).isoformat()
    assert log(client)["count"] == 1


def test_a_prediction_has_at_most_one_alert(client, engine):
    run_replay(client, steps=2)
    with Session(engine) as session:
        stored = session.scalars(select(Alert)).one()
        alert_service.save_alert(session, alert_service.Alert("actual", 500, 400),
                                 stored.replay_session_id, stored.prediction_id, stored.reading_ts)
        with pytest.raises(IntegrityError):
            session.commit()


def test_storage_problem(client, engine):
    Alert.__table__.drop(engine)
    assert client.get("/api/alerts").status_code == 503
