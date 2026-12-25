"""Reproducible model training and scoring for FR-05 and FR-06."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.validation import check_is_fitted


SEED = 42


@dataclass
class Split:
    X_train: pd.DataFrame
    y_train: pd.Series
    X_val: pd.DataFrame
    y_val: pd.Series
    X_test: pd.DataFrame
    y_test: pd.Series


def chronological_split(X, y, total_rows):
    """Split at 70% and 85% of the original chronological row positions.

    The six next-step warmup rows are omitted from training only, so both
    modes are evaluated on the same validation and test periods.
    """
    if y is None or not X.index.equals(y.index):
        raise ValueError("Features and target must have aligned indices")
    if not X.index.is_unique or not X.index.is_monotonic_increasing:
        raise ValueError("Expected sorted, unique original row positions")
    if not pd.api.types.is_integer_dtype(X.index.dtype):
        raise ValueError("Expected integer row positions")
    if len(X) == 0 or X.index.min() < 0 or X.index.max() >= total_rows:
        raise ValueError("Row positions are outside the source data")
    if not np.isfinite(X.to_numpy(dtype=float)).all() or not np.isfinite(y.to_numpy(dtype=float)).all():
        raise ValueError("All features and targets must be finite")
    if (y < 0).any():
        raise ValueError("Energy measurements cannot be negative")
    train_end, val_end = int(total_rows * 0.70), int(total_rows * 0.85)
    masks = (X.index < train_end,
             (X.index >= train_end) & (X.index < val_end),
             X.index >= val_end)
    parts = []
    for mask in masks:
        if mask.sum() < 2:
            raise ValueError("Each chronological split needs at least two rows")
        parts.extend((X.loc[mask], y.loc[mask]))
    return Split(*parts)


class PersistenceBlendRegressor(RegressorMixin, BaseEstimator):
    """Blend a learned median forecast with the last observed energy value."""

    def __init__(self, estimator, weight=0.5):
        self.estimator = estimator
        self.weight = weight

    def fit(self, X, y):
        if not 0 <= self.weight <= 1:
            raise ValueError("weight must be between 0 and 1")
        self.estimator_ = clone(self.estimator).fit(X, y)
        return self

    def predict(self, X):
        check_is_fitted(self, "estimator_")
        learned = self.estimator_.predict(X)
        return (1 - self.weight) * X["lag_1"].to_numpy() + self.weight * learned


TIME_LIGHTS = ["lights_wh", "hour", "weekday", "is_weekend", "hour_sin", "hour_cos"]
LAGS = ["lag_1", "lag_2", "lag_3", "rolling_mean_6"]


def median_model(columns=None):
    """A regularized, shallow tree model targeting median (absolute error)."""
    steps = []
    if columns is not None:
        steps.append(("select", ColumnTransformer(
            [("selected", "passthrough", columns)], remainder="drop",
        )))
    steps.append(("model", HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=120, max_leaf_nodes=15,
        min_samples_leaf=30, learning_rate=0.06,
        l2_regularization=2.0, random_state=SEED,
        )))
    return Pipeline(steps)


def candidates(mode="what_if"):
    if mode not in ("what_if", "next_step"):
        raise ValueError("Unknown prediction mode")
    models = {
        "linear_regression": Pipeline([
            ("scale", StandardScaler()),
            ("model", LinearRegression()),
        ]),
        "random_forest": Pipeline([
            ("model", RandomForestRegressor(
                n_estimators=100, min_samples_leaf=3, max_features=0.8,
                random_state=SEED, n_jobs=-1,
            )),
        ]),
        "gradient_boosting": Pipeline([
            ("model", GradientBoostingRegressor(
                n_estimators=150, learning_rate=0.05, max_depth=3,
                loss="huber", random_state=SEED,
            )),
        ]),
    }
    # MAE-aligned estimators: limit sensitivity to spikes and irrelevant inputs.
    models["median_boost_all"] = median_model()
    if mode == "what_if":
        # Preserve the full input interface while restricting this candidate
        # to stable time and lighting signals.
        models["median_boost_time_lights"] = median_model(TIME_LIGHTS)
        models["median_boost_time"] = median_model(TIME_LIGHTS[1:])
    else:
        models["median_boost_lags"] = median_model(LAGS)
        models["median_boost_lags_time_lights"] = median_model(LAGS + TIME_LIGHTS)
        for weight in (0.25, 0.50):
            models[f"persistence_blend_{int(weight * 100)}"] = Pipeline([
                ("model", PersistenceBlendRegressor(
                    median_model(LAGS + TIME_LIGHTS), weight=weight,
                )),
            ])
    return models


def predict_wh(model, X):
    """Convert negative regression estimates to physically valid Wh."""
    return np.maximum(0.0, np.asarray(model.predict(X), dtype=float))


def scores(actual, predicted):
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)),
    }


def baseline_predictions(mode, split):
    if mode == "what_if":
        # Train mean only; never calculate it from validation/test labels.
        mean = float(split.y_train.mean())
        return "mean", np.full(len(split.y_val), mean), np.full(len(split.y_test), mean)
    if mode == "next_step":
        # The last observed appliance reading is the persistence forecast.
        return "persistence", split.X_val["lag_1"].to_numpy(), split.X_test["lag_1"].to_numpy()
    raise ValueError("Unknown prediction mode")


def fit_candidates(mode, split, record_candidate=None, estimators=None):
    """Fit on train and score only validation; do not access test targets."""
    validation = {}
    fitted = {}
    for algorithm, model in (estimators if estimators is not None else candidates(mode)).items():
        model.fit(split.X_train, split.y_train)
        result = scores(split.y_val, predict_wh(model, split.X_val))
        validation[algorithm] = result
        fitted[algorithm] = model
        if record_candidate is not None:
            record_candidate(mode, algorithm, model, result)
    if not fitted:
        raise ValueError("At least one candidate is required")
    winner = min(validation, key=lambda algorithm: validation[algorithm]["mae"])
    return winner, fitted[winner], validation


def validate_mode(mode, split):
    """Diagnostic run for selecting models without scoring the test data."""
    if mode == "what_if":
        name = "mean"
        prediction = np.full(len(split.y_val), float(split.y_train.mean()))
    elif mode == "next_step":
        name = "persistence"
        prediction = split.X_val["lag_1"].to_numpy()
    else:
        raise ValueError("Unknown prediction mode")
    winner, _, validation = fit_candidates(mode, split)
    return {
        "baseline": name,
        "baseline_validation": scores(split.y_val, prediction),
        "candidate_validation": validation,
        "selected_algorithm": winner,
        "validation": validation[winner],
    }


def train_mode(mode, split, record_candidate=None, estimators=None):
    """Pick the lowest validation MAE, then score only that model on test."""
    name, val_prediction, test_prediction = baseline_predictions(mode, split)
    baseline = {
        "name": name,
        "validation": scores(split.y_val, val_prediction),
        "test": scores(split.y_test, test_prediction),
    }
    winner, model, validation = fit_candidates(mode, split, record_candidate, estimators)
    test_metrics = scores(split.y_test, predict_wh(model, split.X_test))
    report = {
        "baseline": baseline,
        "candidate_validation": validation,
        "selected_algorithm": winner,
        "validation": validation[winner],
        "test": test_metrics,
        "beats_baseline_on_test_mae": test_metrics["mae"] < baseline["test"]["mae"],
        "counts": {
            "train": len(split.y_train),
            "validation": len(split.y_val),
            "test": len(split.y_test),
        },
    }
    return model, report
