import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.db import make_engine
from src.backend.app.main import app
from src.backend.ingest.loader import IngestionJob

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"
DAY = {"start": "2016-01-12T00:00:00", "end": "2016-01-12T23:50:00"}


def client_for(engine):
    def session():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = session
    return TestClient(app)


@pytest.fixture
def client(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'api.db').as_posix()}")
    IngestionJob(SAMPLE, engine).run()
    yield client_for(engine)
    app.dependency_overrides.clear()
    engine.dispose()


def test_range_returns_exact_rows_and_fields(client):
    body = client.get("/api/measurements", params={**DAY, "fields": "Appliances,T1"}).json()
    assert body["count"] == len(body["points"]) == 144
    assert set(body["points"][0]) == {"timestamp", "appliances_wh", "t1"}
    assert body["points"][0]["timestamp"] == DAY["start"]
    assert not body["downsampled"]


def test_summary_matches_points(client):
    body = client.get("/api/measurements", params={**DAY, "fields": "t1"}).json()
    values = [p["t1"] for p in body["points"]]
    summary = client.get("/api/measurements/summary", params={**DAY, "fields": "t1"}).json()
    assert summary["summary"]["t1"]["mean"] == pytest.approx(sum(values) / len(values))
    assert summary["summary"]["t1"]["max"] == max(values)


@pytest.mark.parametrize("params", [
    {},
    {"start": "abc", "end": DAY["end"]},
    {"start": DAY["end"], "end": DAY["start"]},
    {"start": "2020-01-01T00:00:00", "end": "2020-01-02T00:00:00"},
    {**DAY, "fields": "nope"},
    {"start": DAY["start"] + "Z", "end": DAY["end"] + "Z"},
])
@pytest.mark.parametrize("path", ["/api/measurements", "/api/measurements/summary"])
def test_bad_input_is_422(client, path, params):
    assert client.get(path, params=params).status_code == 422


def test_no_data_is_503(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")
    try:
        assert client_for(engine).get("/api/measurements", params=DAY).status_code == 503
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_query_is_fast(client):
    started = time.perf_counter()
    assert client.get("/api/measurements", params=DAY).status_code == 200
    assert time.perf_counter() - started < 2
