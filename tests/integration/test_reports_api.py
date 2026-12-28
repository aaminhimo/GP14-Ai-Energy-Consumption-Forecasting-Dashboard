"""Summary report and CSV export (FR-16, NFR-03)."""
import csv
from datetime import datetime, timedelta
import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.app.models import Alert, Measurement, Prediction, ReplaySession
from src.backend.app.services import comparison_service
from src.ml.features import CONDITION_COLUMNS
from src.ml.run_records import ModelRun

FIRST = datetime(2016, 5, 1)
PATH = "/api/reports/summary"
PERIOD = {"start": "2016-05-01T00:00:00", "end": "2016-05-02T23:50:00"}
ERRORS = {"mae": 12.3456, "rmse": 20.5, "r2": 0.5}


def compared(session, start, end):
    return {"model_version": "v-report", "includes_training_data": False, "metrics": ERRORS, "points": []}


@pytest.fixture
def engine(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{(tmp_path / 'reports.db').as_posix()}")
    monkeypatch.setattr(app_module.measurements, "get_engine", lambda: engine)
    monkeypatch.setattr(app_module, "MODEL_PATH", tmp_path / "missing.joblib")
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine):
    """1 May has 144 readings of 100 Wh, and 2 May has 144 of 50 Wh with one of 600 Wh."""
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([Measurement(
            timestamp=FIRST + timedelta(minutes=10 * i),
            appliances_wh=600 if i == 200 else 100 if i < 144 else 50,
            **{name: 20.0 for name in CONDITION_COLUMNS},
        ) for i in range(288)])
        session.add(ModelRun(
            version="v-report-next_step", algorithm="test", trained_at=FIRST,
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test"))
        session.flush()
        # The same reading was replayed twice, so it has two alerts.
        for _ in range(2):
            replay = ReplaySession(start_ts=FIRST, cursor_ts=FIRST, speed=60, threshold_wh=400, status="finished")
            prediction = Prediction(measurement_id=201, model_run_id=1, source="replay",
                                    input_features={}, predicted_wh=300)
            session.add_all([replay, prediction])
            session.flush()
            session.add(Alert(
                replay_session_id=replay.id, prediction_id=prediction.id, kind="actual",
                reading_ts=FIRST + timedelta(minutes=2000), value_wh=600, threshold_wh=400))
        session.commit()
    with TestClient(app_module.app) as client:
        yield client


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setattr(comparison_service, "compare", compared)


def test_report_values(client, model):
    response = client.get(PATH, params=PERIOD)
    assert response.status_code == 200, response.text
    body = response.json()
    second = 143 * 50 + 600
    assert body["count"] == 288
    assert body["energy"] == {
        "total_wh": 14400 + second, "mean_wh": pytest.approx((14400 + second) / 288), "min_wh": 50, "max_wh": 600}
    assert body["days"] == [
        {"date": "2016-05-01", "readings": 144, "total_wh": 14400, "mean_wh": 100, "max_wh": 100},
        {"date": "2016-05-02", "readings": 144, "total_wh": second,
         "mean_wh": pytest.approx(second / 144), "max_wh": 600}]
    assert body["metrics"] == ERRORS
    assert body["model_version"] == "v-report"
    assert (body["alerts"]["count"], body["alerts"]["readings"]) == (2, 1)
    assert [a["value_wh"] for a in body["alerts"]["items"]] == [600, 600]


def test_only_the_chosen_period_is_used(client, model):
    body = client.get(PATH, params={**PERIOD, "end": "2016-05-01T23:50:00"}).json()
    assert body["count"] == 144
    assert len(body["days"]) == 1
    assert body["alerts"] == {"count": 0, "readings": 0, "items": []}


def test_report_without_a_model(client):
    body = client.get(PATH, params=PERIOD).json()
    assert body["count"] == 288
    assert body["model_version"] is None
    assert body["metrics"] == {"mae": None, "rmse": None, "r2": None}


def test_csv_matches_the_report(client, model):
    report = client.get(PATH, params=PERIOD).json()
    response = client.get(PATH, params={**PERIOD, "format": "csv"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == (
        'attachment; filename="energy-report-2016-05-01-to-2016-05-02.csv"')
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert list(rows[0]) == ["section", "time", "item", "value", "unit"]

    def value(section, item, time=""):
        [row] = [r for r in rows if (r["section"], r["item"], r["time"]) == (section, item, time)]
        return float(row["value"])

    assert value("period", "readings") == report["count"]
    assert value("energy", "total") == report["energy"]["total_wh"]
    for day in report["days"]:
        assert value("day", "total", day["date"]) == day["total_wh"]
        assert value("day", "mean", day["date"]) == pytest.approx(day["mean_wh"], abs=0.001)
    assert value("model", "mae") == pytest.approx(ERRORS["mae"], abs=0.001)
    alerts = [r for r in rows if r["section"] == "alert"]
    assert [(r["time"], r["item"], r["value"]) for r in alerts] == [
        ("2016-05-02 09:20:00", "actual above 400 Wh", "600.0")] * 2


def test_csv_without_a_model(client):
    rows = list(csv.DictReader(io.StringIO(client.get(PATH, params={**PERIOD, "format": "csv"}).text)))
    model = {r["item"]: r["value"] for r in rows if r["section"] == "model"}
    assert model == {"version": "not available", "mae": "", "rmse": "", "r2": ""}


def test_period_between_two_readings(client, model):
    period = {"start": "2016-05-01T00:01:00", "end": "2016-05-01T00:05:00"}
    body = client.get(PATH, params=period).json()
    assert (body["count"], body["energy"], body["days"]) == (0, None, [])
    assert client.get(PATH, params={**period, "format": "csv"}).status_code == 200


@pytest.mark.parametrize("change", [
    {"format": "pdf"}, {"start": "yesterday", "format": "csv"},
    {"start": "yesterday"}, {"start": None},
    {"start": "2016-05-03T00:00:00"}, {"start": "2016-05-01T00:00:00Z"},
    {"start": "2017-01-01T00:00:00", "end": "2017-01-02T00:00:00"},
])
def test_invalid_request(client, change):
    query = {k: v for k, v in {**PERIOD, **change}.items() if v is not None}
    response = client.get(PATH, params=query)
    assert response.status_code == 422
    assert response.json()["detail"]


def test_no_data(engine):
    with TestClient(app_module.app) as client:
        response = client.get(PATH, params=PERIOD)
    assert response.status_code == 503
    assert response.json()["detail"].startswith("no data")
