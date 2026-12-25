import json

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline

from src.backend.app.db import make_engine
from src.backend.app.models import Measurement
from src.ml.features import CONDITION_COLUMNS
from src.ml.run_records import ModelRun
from src.ml.train import prepare_features, train_all


def sample_frame():
    rng = np.random.default_rng(42)
    frame = pd.DataFrame({
        "timestamp": pd.date_range("2016-01-01", periods=100, freq="10min"),
        "appliances_wh": (50 + np.arange(100) % 20).astype(int),
    })
    for column in CONDITION_COLUMNS:
        frame[column] = rng.uniform(10, 20, 100)
    frame["lights_wh"] = frame["lights_wh"].astype(int)
    return frame


def test_condition_timing():
    frame = sample_frame()
    current, yc = prepare_features(frame, "next_step", "current")
    previous, yp = prepare_features(frame, "next_step", "previous")
    assert current.index[0] == previous.index[0] == 6
    assert current.iloc[0]["t1"] == frame.iloc[6]["t1"]
    assert previous.iloc[0]["t1"] == frame.iloc[5]["t1"]
    assert previous.iloc[0]["lag_1"] == frame.iloc[5]["appliances_wh"]
    pd.testing.assert_series_equal(yc, yp)


def test_artifact_and_model_run_rows(tmp_path):
    engine = make_engine("sqlite:///" + (tmp_path / "test.db").as_posix())
    try:
        Measurement.__table__.create(engine)
        frame = sample_frame()
        with engine.begin() as connection:
            connection.execute(Measurement.__table__.insert(), frame.to_dict("records"))

        report = train_all(
            engine, root=tmp_path, track=False,
            estimators=lambda: {"linear": Pipeline([("model", LinearRegression())])},
        )
        artifact = joblib.load(tmp_path / "models" / "energy_model.joblib")
        assert set(artifact["models"]) == {"what_if", "next_step"}
        assert len(artifact["feature_names"]["what_if"]) == 30
        assert len(artifact["feature_names"]["next_step"]) == 34
        assert artifact["next_step_conditions"] == "current"
        assert artifact["version"] == report["version"]
        assert json.loads((tmp_path / "models" / "metrics.json").read_text()) == report
        assert report["modes"]["next_step"]["counts"] == {"train": 64, "validation": 15, "test": 15}
        with Session(engine) as session:
            rows = session.scalars(select(ModelRun)).all()
            assert {row.version for row in rows} == set(artifact["model_run_versions"].values())
            assert all((tmp_path / row.artifact_path).is_file() for row in rows)
    finally:
        engine.dispose()
