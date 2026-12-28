import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from src.ml.features import MODES, TARGET, feature_names
from src.ml.model_store import ModelStore, ModelUnavailableError


def bundle():
    version = "v0.5.0-unit-test"
    names = {mode: feature_names(mode) for mode in MODES}
    models = {}
    for mode, columns in names.items():
        X = pd.DataFrame(np.random.default_rng(42).normal(size=(60, len(columns))), columns=columns)
        models[mode] = LinearRegression().fit(X, X["t1"] + 100)
    return {
        "version": version, "target": TARGET, "next_step_conditions": "current",
        "models": models, "feature_names": names,
        "model_run_versions": {mode: f"{version}-{mode}" for mode in MODES},
    }


class ModelStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "energy_model.joblib"
        self.store = ModelStore()

    def test_missing_model_has_clear_error(self):
        self.assertFalse(self.store.load(self.path))
        self.assertFalse(self.store.is_loaded())
        with self.assertRaises(ModelUnavailableError):
            self.store.get_model_version()

    def test_valid_bundle(self):
        joblib.dump(bundle(), self.path)
        self.assertTrue(self.store.load(self.path))
        self.assertEqual(self.store.get_model_version(), "v0.5.0-unit-test")
        self.assertEqual(self.store.get_model_run_version("what_if"), "v0.5.0-unit-test-what_if")
        self.assertEqual(self.store.next_step_conditions, "current")

    def test_incompatible_feature_order_rejected(self):
        artifact = bundle()
        artifact["feature_names"]["what_if"].reverse()
        joblib.dump(artifact, self.path)
        self.assertFalse(self.store.load(self.path))
        self.assertFalse(self.store.is_loaded())

    def test_unfitted_model_rejected(self):
        artifact = bundle()
        artifact["models"]["what_if"] = LinearRegression()
        joblib.dump(artifact, self.path)
        self.assertFalse(self.store.load(self.path))

    def test_failed_reload_clears_previous_bundle(self):
        joblib.dump(bundle(), self.path)
        self.assertTrue(self.store.load(self.path))
        self.path.write_bytes(b"invalid artifact")
        self.assertFalse(self.store.load(self.path))
        with self.assertRaises(ModelUnavailableError):
            self.store.get_model("next_step")
