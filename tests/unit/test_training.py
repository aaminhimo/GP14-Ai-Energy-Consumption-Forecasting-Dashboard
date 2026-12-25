import unittest

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.pipeline import Pipeline

from src.ml.training import (
    baseline_predictions, candidates, chronological_split, predict_wh, scores, train_mode,
)


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.X = pd.DataFrame({"sensor": np.arange(100), "lag_1": np.arange(100) + 1})
        self.y = pd.Series(np.arange(100) + 2)
        self.split = chronological_split(self.X, self.y, 100)

    def test_chronological_split(self):
        self.assertEqual((len(self.split.y_train), len(self.split.y_val), len(self.split.y_test)), (70, 15, 15))
        self.assertEqual(self.split.X_train.index[-1], 69)
        self.assertEqual(self.split.X_val.index[0], 70)
        self.assertEqual(self.split.X_test.index[0], 85)

    def test_warmup_does_not_move_validation_dates(self):
        split = chronological_split(self.X.iloc[6:], self.y.iloc[6:], 100)
        self.assertEqual((len(split.y_train), len(split.y_val), len(split.y_test)), (64, 15, 15))
        self.assertEqual(split.X_test.index[0], 85)

    def test_mean_uses_training_only(self):
        name, val, test = baseline_predictions("what_if", self.split)
        self.assertEqual(name, "mean")
        np.testing.assert_array_equal(val, np.repeat(self.y.iloc[:70].mean(), 15))
        np.testing.assert_array_equal(test, val)

    def test_persistence_uses_observed_previous_value(self):
        name, val, test = baseline_predictions("next_step", self.split)
        self.assertEqual(name, "persistence")
        np.testing.assert_array_equal(val, self.split.X_val.lag_1)
        np.testing.assert_array_equal(test, self.split.X_test.lag_1)

    def test_identical_predictions_have_zero_error(self):
        self.assertEqual(scores([1, 2, 3], [1, 2, 3]), {"mae": 0.0, "rmse": 0.0, "r2": 1.0})

    def test_linear_scaler_fits_training_only(self):
        model = candidates()["linear_regression"]
        model.fit(self.split.X_train, self.split.y_train)
        np.testing.assert_allclose(model.named_steps["scale"].mean_, self.split.X_train.mean())
        self.assertNotEqual(model.named_steps["scale"].mean_[0], self.X.sensor.mean())

    def test_negative_predictions_are_clipped(self):
        model = DummyRegressor(strategy="constant", constant=-10).fit(self.X, self.y)
        self.assertTrue((predict_wh(model, self.X) == 0).all())

    def test_selection_uses_validation_not_test(self):
        # Validation labels prefer 10, test labels prefer 100.
        X = pd.DataFrame({"sensor": range(100)})
        y = pd.Series([10] * 85 + [100] * 15)
        split = chronological_split(X, y, 100)
        choices = {
            "ten": Pipeline([("model", DummyRegressor(strategy="constant", constant=10))]),
            "hundred": Pipeline([("model", DummyRegressor(strategy="constant", constant=100))]),
        }
        _, result = train_mode("what_if", split, estimators=choices)
        self.assertEqual(result["selected_algorithm"], "ten")
        self.assertEqual(result["test"]["mae"], 90.0)
        self.assertFalse(result["beats_baseline_on_test_mae"])

    def test_reject_nonfinite_or_unaligned_data(self):
        bad = self.X.astype(float)
        bad.iloc[0, 0] = np.nan
        with self.assertRaises(ValueError):
            chronological_split(bad, self.y, 100)
        with self.assertRaises(ValueError):
            chronological_split(self.X, self.y.iloc[:-1], 100)


if __name__ == "__main__":
    unittest.main()
