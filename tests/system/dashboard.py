"""A running dashboard with sample data and a small model, for the browser tests."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import threading
import time

import joblib
import numpy as np
import pandas as pd
import pytest
import uvicorn
from playwright.sync_api import Error, sync_playwright
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.ingest.loader import IngestionJob
from src.ml.features import MODES, TARGET, feature_names
from src.ml.run_records import ModelRun

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"
VERSION = "v-page-test"


def _install_model(engine, path):
    """What-if predicts the kitchen temperature + 5, and next-step the previous reading + 5."""
    names = {mode: feature_names(mode) for mode in MODES}
    models = {}
    for mode, columns in names.items():
        X = pd.DataFrame(np.random.default_rng(3).normal(size=(200, len(columns))), columns=columns)
        models[mode] = LinearRegression().fit(X, X["lag_1" if mode == "next_step" else "t1"] + 5)
    joblib.dump({
        "version": VERSION, "target": TARGET, "next_step_conditions": "current",
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"{VERSION}-{mode}" for mode in MODES},
    }, path)
    with Session(engine) as session:
        session.add_all([ModelRun(
            version=f"{VERSION}-{mode}", algorithm="linear_regression", trained_at=datetime(2026, 12, 28),
            val_mae=1, test_mae=1, test_rmse=1, test_r2=0.5, artifact_path="test",
        ) for mode in MODES])
        session.commit()


@contextmanager
def running_dashboard(folder):
    """Start the app on a free port and yield its address."""
    engine = make_engine(f"sqlite:///{(folder / 'system.db').as_posix()}")
    Base.metadata.create_all(engine)
    IngestionJob(SAMPLE, engine).run()
    _install_model(engine, folder / "energy_model.joblib")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(app_module.measurements, "get_engine", lambda: engine)
        patch.setattr(app_module, "MODEL_PATH", folder / "energy_model.joblib")
        running = uvicorn.Server(uvicorn.Config(app_module.app, host="127.0.0.1", port=0, log_level="warning"))
        thread = threading.Thread(target=running.run, daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not running.started:
            assert thread.is_alive() and time.monotonic() < deadline, "the test server did not start"
            time.sleep(0.05)
        yield f"http://127.0.0.1:{running.servers[0].sockets[0].getsockname()[1]}"
        running.should_exit = True
        thread.join(timeout=10)
    engine.dispose()


@contextmanager
def open_browser():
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


@contextmanager
def open_page(browser, address):
    """A tab that fails the test if a script on the page breaks."""
    tab = browser.new_page()
    script_errors = []
    tab.on("pageerror", lambda error: script_errors.append(str(error)))
    tab.goto(address)
    yield tab
    tab.close()
    assert script_errors == []
