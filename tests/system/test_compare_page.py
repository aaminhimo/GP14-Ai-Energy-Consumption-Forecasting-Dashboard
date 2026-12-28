"""System tests for the Comparison page (ST-09 to ST-12 in docs/comparison_design.md).

They need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
"""
from datetime import datetime
import json
import threading
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import uvicorn
from playwright.sync_api import Error, expect, sync_playwright
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.app.services import comparison_service
from src.backend.ingest.loader import IngestionJob
from src.ml.features import MODES, TARGET, feature_names
from src.ml.run_records import ModelRun

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"
START, END = "2016-01-13", "2016-01-13"
API = "**/api/compare?*"
VERSION = "v-page-test"


def install_model(engine, folder):
    """A small model, with 13 January as the start of the unseen data."""
    names = {mode: feature_names(mode) for mode in MODES}
    models = {}
    for mode, columns in names.items():
        X = pd.DataFrame(np.random.default_rng(3).normal(size=(200, len(columns))), columns=columns)
        models[mode] = LinearRegression().fit(X, X["lag_1" if mode == "next_step" else "t1"] + 5)
    joblib.dump({
        "version": VERSION, "target": TARGET, "next_step_conditions": "current",
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"{VERSION}-{mode}" for mode in MODES},
    }, folder / "energy_model.joblib")
    (folder / "metrics.json").write_text(json.dumps({
        "version": VERSION,
        "chronological_periods": {"test": [f"{START} 00:00:00", "2016-01-14 16:50:00"]},
    }), encoding="utf-8")
    with Session(engine) as session:
        session.add_all([ModelRun(
            version=f"{VERSION}-{mode}", algorithm="linear_regression", trained_at=datetime(2026, 12, 28),
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test",
        ) for mode in MODES])
        session.commit()


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    folder = tmp_path_factory.mktemp("compare")
    engine = make_engine(f"sqlite:///{(folder / 'system.db').as_posix()}")
    Base.metadata.create_all(engine)
    IngestionJob(SAMPLE, engine).run()
    install_model(engine, folder)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(app_module.measurements, "get_engine", lambda: engine)
        patch.setattr(app_module, "MODEL_PATH", folder / "energy_model.joblib")
        patch.setattr(comparison_service, "METRICS_PATH", folder / "metrics.json")
        running = uvicorn.Server(uvicorn.Config(app_module.app, host="127.0.0.1", port=0, log_level="warning"))
        thread = threading.Thread(target=running.run, daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not running.started:
            assert thread.is_alive() and time.monotonic() < deadline, "the test server did not start"
            time.sleep(0.05)
        port = running.servers[0].sockets[0].getsockname()[1]
        yield f"http://127.0.0.1:{port}"
        running.should_exit = True
        thread.join(timeout=10)
    engine.dispose()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        for channel in ("chrome", "msedge"):
            try:
                opened = p.chromium.launch(channel=channel)
                break
            except Error:
                continue
        else:
            pytest.skip("Google Chrome or Microsoft Edge is needed for the system tests")
        yield opened
        opened.close()


@pytest.fixture
def page(server, browser):
    tab = browser.new_page()
    script_errors = []
    tab.on("pageerror", lambda error: script_errors.append(str(error)))
    tab.goto(server)
    tab.click("#nav >> text=Comparison")
    expect(tab.locator("#nav [aria-current=page]")).to_have_text("Comparison")
    # The page's own first request has been answered: its dates are outside the sample data.
    expect(tab.locator("#message")).to_contain_text("range is outside the data")
    expect(tab.locator("#show")).to_be_enabled()
    yield tab
    tab.close()
    assert script_errors == []


def show(page, start=START, end=END):
    page.fill("#start", start)
    page.fill("#end", end)
    page.click("#show")
    expect(page.locator("#show")).to_be_enabled()


def show_sample(page, start=START):
    show(page, start)
    expect(page.locator("#chart-compare .main-svg").first).to_be_visible()


def expect_cleared(page, message):
    expect(page.locator("#message")).to_have_text(message)
    expect(page.locator("#chart-compare")).to_be_hidden()
    expect(page.locator("#errors")).to_be_hidden()


def api(page, server, start=START):
    response = page.request.get(f"{server}/api/compare", params={
        "start": f"{start}T00:00:00", "end": f"{END}T23:50:00"})
    assert response.status == 200
    return response.json()


def test_st09_chart_shows_both_series_in_the_period(page, server):
    show_sample(page)
    drawn = page.evaluate(
        "() => document.getElementById('chart-compare').data.map(t => ({name: t.name, x: t.x, y: t.y}))")
    points = api(page, server)["points"]
    assert [trace["name"] for trace in drawn] == ["Actual", "Predicted"]
    for trace, field in zip(drawn, ("actual_wh", "predicted_wh")):
        assert trace["x"][0] == f"{START}T00:00:00"
        assert trace["x"][-1] == f"{END}T23:50:00"
        assert len(trace["x"]) == 144
        assert trace["y"] == [point[field] for point in points]


def test_st10_error_table_matches_the_api(page, server):
    show_sample(page)
    body = api(page, server)
    rows = page.locator("#error-rows tr")
    expect(rows).to_have_count(3)
    assert rows.locator("th").all_inner_texts() == ["MAE", "RMSE", "R²"]
    for index, (field, digits) in enumerate((("mae", 1), ("rmse", 1), ("r2", 3))):
        shown = float(rows.nth(index).locator("td").first.inner_text())
        assert shown == pytest.approx(body["metrics"][field], abs=0.501 * 10 ** -digits)
    expect(page.locator("#model-version")).to_have_text(VERSION)


def test_st10_r2_not_available(page, server):
    body = api(page, server)
    body["metrics"]["r2"] = None
    page.route(API, lambda route: route.fulfill(status=200, json=body))
    show_sample(page)
    expect(page.locator("#error-rows tr").nth(2).locator("td").first).to_have_text("Not available")


def test_st11_training_data_note(page):
    show_sample(page, "2016-01-12")
    expect(page.locator("#message")).to_contain_text("data the model was trained on")
    show_sample(page)
    expect(page.locator("#message")).to_be_hidden()


def test_st11_training_period_not_known(page, server):
    body = api(page, server)
    body["includes_training_data"] = None
    page.route(API, lambda route: route.fulfill(status=200, json=body))
    show_sample(page)
    expect(page.locator("#message")).to_have_text(
        "It is not known whether the model was trained on this period.")


def test_downsampling_message(page, server):
    body = api(page, server)
    body.update(count=19729, downsampled=True)
    page.route(API, lambda route: route.fulfill(status=200, json=body))
    show_sample(page)
    expect(page.locator("#message")).to_have_text(
        "Showing 144 of 19,729 readings. The error values use all of them.")


@pytest.mark.parametrize("start, end, message", [
    ("2016-01-14", "2016-01-13", "The start date must not be after the end date."),
    ("", END, "Choose a start date and an end date."),
])
def test_st12_invalid_dates_send_no_request(page, start, end, message):
    show_sample(page)
    sent = []
    page.on("request", lambda request: sent.append(request.url))
    show(page, start, end)
    expect_cleared(page, message)
    assert sent == []


@pytest.mark.parametrize("status, body, message", [
    (422, {"detail": "range is outside the data"}, "range is outside the data"),
    (422, {"detail": [{"msg": "Input should be a valid datetime"}]}, "Input should be a valid datetime"),
    (503, {"detail": "no data loaded; run the ingestion job"}, "No data has been loaded yet."),
    (503, {"detail": "model unavailable; run the training pipeline"}, "No trained model is available yet."),
    (503, {"detail": "prediction storage unavailable"},
     "The predictions could not be read or stored. Try again."),
    (200, {"count": 0, "points": []}, "There is nothing to compare for this period."),
])
def test_st12_api_problems_clear_the_results(page, status, body, message):
    show_sample(page)
    page.route(API, lambda route: route.fulfill(status=status, json=body))
    show(page)
    expect_cleared(page, message)


def test_st12_server_cannot_be_reached(page):
    show_sample(page)
    page.route(API, lambda route: route.abort())
    show(page)
    expect_cleared(page, "The server is not responding. Try again.")
