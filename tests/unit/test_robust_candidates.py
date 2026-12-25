import unittest

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor

from src.ml.training import (
    LAGS, TIME_LIGHTS, PersistenceBlendRegressor, candidates, predict_wh,
)


class RobustCandidateTests(unittest.TestCase):
    def test_persistence_blend(self):
        X = pd.DataFrame({"lag_1": [40.0, 80.0]})
        y = pd.Series([100.0, 100.0])
        model = PersistenceBlendRegressor(DummyRegressor(strategy="mean"), weight=0.25)
        model.fit(X, y)
        np.testing.assert_allclose(model.predict(X), [55.0, 85.0])

    def test_robust_candidates_preserve_input_interface(self):
        rng = np.random.default_rng(42)
        X = pd.DataFrame(rng.uniform(0, 50, (100, len(TIME_LIGHTS + LAGS))),
                         columns=TIME_LIGHTS + LAGS)
        y = pd.Series(50 + rng.uniform(0, 20, 100))
        for mode in ("what_if", "next_step"):
            for name, model in candidates(mode).items():
                if name.startswith(("median_boost", "persistence_blend")):
                    model.fit(X, y)
                    self.assertEqual(len(predict_wh(model, X)), len(y))


if __name__ == "__main__":
    unittest.main()
