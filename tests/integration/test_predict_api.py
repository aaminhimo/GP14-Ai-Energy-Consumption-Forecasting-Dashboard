from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.linear_model import LinearRegression
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.backend.app import main as app_module
from src.backend.app.db import Base, make_engine
from src.backend.app.models import Measurement, Prediction
from src.ml.features import CONDITION_COLUMNS, MODES, TARGET, feature_names
from src.ml.run_records import ModelRun


class PredictionAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.path = root / "energy_model.joblib"
        self.engine = make_engine("sqlite:///" + (root / "test.db").as_posix())
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.version = "v0.5.0-api-test"
        names, models = {mode: feature_names(mode) for mode in MODES}, {}
        for mode, columns in names.items():
            X = pd.DataFrame(np.random.default_rng(13).normal(size=(100, len(columns))), columns=columns)
            models[mode] = LinearRegression().fit(X, X["t1"] + 100)
        joblib.dump({
            "version": self.version, "target": TARGET, "next_step_conditions": "current",
            "models": models, "feature_names": names,
            "model_run_versions": {mode: f"{self.version}-{mode}" for mode in MODES},
        }, self.path)
        with Session(self.engine) as session:
            session.add(Measurement(
                timestamp=datetime(2016, 5, 1), appliances_wh=50,
                **{name: 10 if name == "lights_wh" else 20.0 for name in CONDITION_COLUMNS},
            ))
            for mode in MODES:
                session.add(ModelRun(
                    version=f"{self.version}-{mode}", algorithm="linear_regression",
                    trained_at=datetime(2026, 12, 26), val_mae=1, test_mae=1,
                    test_rmse=1, test_r2=0.5, artifact_path=str(self.path),
                ))
            session.commit()
        self.payload = {"timestamp": "2016-05-01T12:00:00",
                        "conditions": {name: 20.0 for name in CONDITION_COLUMNS}}
        self.addCleanup(patch.stopall)
        patch.object(app_module.measurements, "get_engine", return_value=self.engine).start()
        patch.object(app_module, "MODEL_PATH", self.path).start()

    def test_predict_persists_and_retrieves(self):
        with TestClient(app_module.app) as client:
            self.assertTrue(client.get("/api/health").json()["model_loaded"])
            response = client.post("/api/predict", json=self.payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertAlmostEqual(response.json()["predicted_wh"], 120.0)
            self.assertEqual(response.json()["unit"], "Wh")
            self.assertEqual(response.json()["model_version"], self.version)
            listing = client.get("/api/predictions").json()
            self.assertEqual(len(listing), 1)
            stored = listing[0]
            self.assertEqual(stored["source"], "whatif")
            self.assertIsNone(stored["measurement_id"])
            self.assertEqual(stored["model_run_version"], self.version + "-what_if")
            self.assertEqual(stored["input_features"]["t1"], 20.0)
            self.assertNotIn(TARGET, stored["input_features"])
            self.assertEqual(client.get(f"/api/predictions/{stored['id']}").json(), stored)
            self.assertEqual(client.get("/api/predictions/999").status_code, 404)
            self.assertEqual(client.get("/api/predictions?limit=0").status_code, 422)
            self.assertEqual(client.get("/api/predictions?offset=1").json(), [])
            with Session(self.engine) as session:
                self.assertEqual(len(session.scalars(select(Prediction)).all()), 1)

    def test_invalid_input_returns_field_errors_without_storing(self):
        with TestClient(app_module.app) as client:
            bad_conditions = dict(self.payload["conditions"])
            del bad_conditions["t1"]
            for payload in (
                dict(self.payload, conditions=bad_conditions),
                dict(self.payload, conditions=dict(self.payload["conditions"], t1="20")),
                dict(self.payload, conditions=dict(self.payload["conditions"], t1=True)),
                dict(self.payload, conditions=dict(self.payload["conditions"], unknown=3)),
                dict(self.payload, timestamp="2016-05-01T12:00:00Z"),
                dict(self.payload, timestamp="2016-05-01"),
            ):
                response = client.post("/api/predict", json=payload)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertIsInstance(response.json()["detail"], list)
            import json
            payload = dict(self.payload, conditions=dict(self.payload["conditions"], t1=float("nan")))
            response = client.post("/api/predict", content=json.dumps(payload),
                                   headers={"Content-Type": "application/json"})
            self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(client.get("/api/predictions").json(), [])

    def test_missing_model_does_not_break_history_or_retrieval(self):
        with TestClient(app_module.app) as client:
            self.assertEqual(client.post("/api/predict", json=self.payload).status_code, 200)
        self.path.unlink()
        with TestClient(app_module.app) as client:
            self.assertFalse(client.get("/api/health").json()["model_loaded"])
            self.assertEqual(client.post("/api/predict", json=self.payload).status_code, 503)
            self.assertEqual(len(client.get("/api/predictions").json()), 1)
            self.assertEqual(client.get("/api/measurements", params={
                "start": "2016-05-01T00:00:00", "end": "2016-05-01T00:10:00",
            }).status_code, 200)

    def test_missing_run_does_not_store(self):
        with Session(self.engine) as session:
            row = session.scalar(select(ModelRun).where(ModelRun.version == self.version + "-what_if"))
            session.delete(row)
            session.commit()
        with TestClient(app_module.app) as client:
            self.assertEqual(client.post("/api/predict", json=self.payload).status_code, 503)
            self.assertEqual(client.get("/api/predictions").json(), [])
