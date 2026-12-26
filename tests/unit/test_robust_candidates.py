import unittest
from itertools import product

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor

from src.ml.features import feature_names
from src.ml.training import (
    LAGS, TIME_LIGHTS, PersistenceBlendRegressor, candidates, predict_wh,
)


class RobustCandidateTests(unittest.TestCase):
    def test_persistence_blend(self):
        X = pd.DataFrame({"lag_1": [40.0, 80.0]})
        y = pd.Series([100.0, 100.0])
        model = PersistenceBlendRegressor(
            DummyRegressor(strategy="mean"), weight=0.25
        )
        model.fit(X, y)
        np.testing.assert_allclose(model.predict(X), [55.0, 85.0])

    def test_robust_candidates_preserve_input_interface(self):
        rng = np.random.default_rng(42)
        X = pd.DataFrame(
            rng.uniform(0, 50, (100, len(TIME_LIGHTS + LAGS))),
            columns=TIME_LIGHTS + LAGS,
        )
        y = pd.Series(50 + rng.uniform(0, 20, 100))
        for mode in ("what_if", "next_step"):
            for name, model in candidates(mode).items():
                if name.startswith(("median_boost", "persistence_blend")):
                    model.fit(X, y)
                    self.assertEqual(len(predict_wh(model, X)), len(y))

    def test_what_if_candidates_keep_all_conditions(self):
        models = candidates("what_if")
        self.assertIn("median_boost_all", models)
        self.assertNotIn("median_boost_time", models)
        self.assertNotIn("median_boost_time_lights", models)

        for model in models.values():
            self.assertNotIn("select", model.named_steps)

    def test_what_if_responds_to_environmental_changes(self):
        scenarios = np.array(list(product(
            [18.0, 26.0],
            [30.0, 60.0],
            [0.0, 80.0],
        )))
        scenarios = np.repeat(scenarios, 60, axis=0)

        X = pd.DataFrame(
            0.0,
            index=range(len(scenarios)),
            columns=feature_names("what_if"),
        )
        X[["t1", "rh_1", "lights_wh"]] = scenarios
        X["hour"] = 12.0

        y = (
            10.0
            + 4.0 * (X["t1"] - 18.0)
            + (X["rh_1"] - 30.0)
            + 0.4 * X["lights_wh"]
        )

        model = candidates("what_if")["median_boost_all"]
        model.fit(X, y)

        original = X.iloc[[0]].copy()
        original_prediction = predict_wh(model, original)[0]

        for column, value in (
            ("t1", 26.0),
            ("rh_1", 60.0),
            ("lights_wh", 80.0),
        ):
            with self.subTest(column=column):
                modified = original.copy()
                modified[column] = value
                prediction = predict_wh(model, modified)[0]
                self.assertGreater(
                    abs(prediction - original_prediction), 1e-6
                )


if __name__ == "__main__":
    unittest.main()