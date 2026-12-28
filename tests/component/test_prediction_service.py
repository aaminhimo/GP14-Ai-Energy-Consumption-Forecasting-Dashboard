from dataclasses import replace
from datetime import datetime
from pathlib import Path
import tempfile
import unittest

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.backend.app.db import Base, make_engine
from src.backend.app.models import Measurement, Prediction
from src.backend.app.services import prediction_service as service
from src.ml.features import CONDITION_COLUMNS, MODES, TARGET, feature_names
from src.ml.model_store import ModelUnavailableError, model_store
from src.ml.run_records import ModelRun


def make_bundle(timing="current"):
    version = "v0.5.0-service-test"
    models = {}
    names = {mode: feature_names(mode) for mode in MODES}
    for mode, columns in names.items():
        X = pd.DataFrame(np.random.default_rng(42).normal(size=(100, len(columns))), columns=columns)
        y = 100 + 2 * X["t1"]
        if mode == "next_step":
            y += X["lag_1"]
        models[mode] = LinearRegression().fit(X, y)
    return {
        "version": version, "target": TARGET, "next_step_conditions": timing,
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"{version}-{mode}" for mode in MODES},
    }


def readings(count=10):
    return pd.DataFrame([
        {"id": index + 1, "timestamp": timestamp, TARGET: 20 + index,
         **{name: float(index + 1) for name in CONDITION_COLUMNS}}
        for index, timestamp in enumerate(pd.date_range("2016-05-01", periods=count, freq="10min"))
    ])


class PredictionServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "energy_model.joblib"
        self.addCleanup(model_store.clear)
        self.engine = make_engine("sqlite:///" + (Path(self.directory.name) / "test.db").as_posix())
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.load_bundle()
        self.frame = readings()
        with Session(self.engine) as session:
            session.add_all([
                Measurement(**dict(row, timestamp=row["timestamp"].to_pydatetime(),
                                   lights_wh=int(row["lights_wh"])))
                for row in self.frame.to_dict("records")
            ])
            session.add_all([
                ModelRun(
                    version=f"v0.5.0-service-test-{mode}", algorithm="linear_regression",
                    trained_at=datetime(2026, 12, 26), val_mae=1, test_mae=1,
                    test_rmse=1, test_r2=0.5, artifact_path="models/test.joblib",
                ) for mode in MODES
            ])
            session.commit()

    def load_bundle(self, timing="current"):
        joblib.dump(make_bundle(timing), self.path)
        self.assertTrue(model_store.load(self.path))

    def test_model_run_version(self):
        self.assertEqual(
            service.get_model_run_version(),
            "v0.5.0-service-test-next_step",
        )
        self.assertEqual(
            service.get_model_run_version("what_if"),
            "v0.5.0-service-test-what_if",
        )
        model_store.clear()
        with self.assertRaises(ModelUnavailableError):
            service.get_model_run_version()

    def test_what_if_changes_with_temperature_and_no_target(self):
        conditions = {name: 20.0 for name in CONDITION_COLUMNS}
        first = service.predict_what_if("2016-05-01T12:00:00", conditions)
        second = service.predict_what_if("2016-05-01T12:00:00", dict(conditions, t1=25.0))
        self.assertAlmostEqual(second.predicted_wh - first.predicted_wh, 10.0)
        self.assertIsNone(first.measurement_id)
        self.assertNotIn(TARGET, first.input_features)
        self.assertEqual(first.model_version, service.get_model_version())

    def test_batch_uses_six_history_rows_and_preserves_alignment(self):
        result = service.predict_next_step_batch(self.frame.iloc[::-1])
        self.assertEqual([item.measurement_id for item in result], [7, 8, 9, 10])
        first = result[0]
        self.assertEqual(first.input_features["lag_1"], 25)
        self.assertAlmostEqual(first.input_features["rolling_mean_6"], 22.5)
        self.assertAlmostEqual(first.predicted_wh, 100 + 2 * 7 + 25)
        self.assertNotIn(TARGET, first.input_features)
        changed = self.frame.copy()
        changed.loc[6, TARGET] = 999
        self.assertAlmostEqual(service.predict_next_step_batch(changed)[0].predicted_wh, first.predicted_wh)

    def test_previous_condition_timing(self):
        self.load_bundle("previous")
        first = service.predict_next_step_batch(self.frame)[0]
        self.assertEqual(first.input_features["t1"], 6)
        self.assertEqual(first.input_features["lag_1"], 25)
        self.assertAlmostEqual(first.predicted_wh, 100 + 2 * 6 + 25)

    def test_invalid_batch_history_and_gaps(self):
        with self.assertRaises(ValueError):
            service.predict_next_step_batch(self.frame.iloc[:6])
        with self.assertRaises(ValueError):
            service.predict_next_step_batch(self.frame.drop(index=3))
        with self.assertRaises(ValueError):
            service.predict_next_step_batch(self.frame.assign(t1=np.nan))

    def test_save_batch_and_caller_rollback(self):
        results = service.predict_next_step_batch(self.frame)
        with Session(self.engine) as session:
            rows = service.save_predictions(session, results, "compare")
            self.assertEqual([row.measurement_id for row in rows], [7, 8, 9, 10])
            self.assertTrue(all(row.id is not None for row in rows))
            self.assertEqual(rows[0].model_run_id, session.scalar(
                select(ModelRun.id).where(ModelRun.version == results[0].model_run_version)
            ))
            session.rollback()
        with Session(self.engine) as session:
            self.assertEqual(session.scalars(select(Prediction)).all(), [])
            rows = service.save_predictions(session, results, "replay")
            self.assertEqual(len(rows), 4)
            session.commit()
        with Session(self.engine) as session:
            self.assertEqual(len(session.scalars(select(Prediction)).all()), 4)

    def test_invalid_reference_and_missing_model_run(self):
        results = service.predict_next_step_batch(self.frame)
        with Session(self.engine) as session:
            with self.assertRaises(ValueError):
                service.save_predictions(session, [replace(results[0], measurement_id=999)], "compare")
            with self.assertRaises(ModelUnavailableError):
                service.save_predictions(session, [replace(
                    results[0], model_version="missing", model_run_version="missing-next_step",
                )], "compare")
            self.assertEqual(session.scalars(select(Prediction)).all(), [])

    def test_unavailable_model(self):
        model_store.clear()
        with self.assertRaises(ModelUnavailableError):
            service.get_model_version()
        with self.assertRaises(ModelUnavailableError):
            service.predict_next_step_batch(self.frame)
