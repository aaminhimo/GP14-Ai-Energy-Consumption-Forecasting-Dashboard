from pathlib import Path

import pytest

from src.backend.app.db import make_engine
from src.backend.ingest.loader import IngestionJob
from src.ml.features import TARGET, build_features, feature_names, load_measurements

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"


@pytest.fixture(scope="module")
def frame(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "f.db"
    engine = make_engine(f"sqlite:///{path.as_posix()}")
    IngestionJob(SAMPLE, engine).run()
    yield load_measurements(engine)
    engine.dispose()


def test_what_if_has_no_target_derived_features(frame):
    X, y = build_features(frame)
    assert list(X.columns) == feature_names("what_if")
    assert len(X) == len(y) == 432
    assert not {TARGET, "lag_1", "rolling_mean_6"} & set(X.columns)


def test_time_features(frame):
    X, _ = build_features(frame)
    first = X.iloc[0]  # Monday 2016-01-11 17:00
    assert (first["hour"], first["weekday"], first["is_weekend"]) == (17, 0, 0)


def test_next_step_lags_use_past_only(frame):
    X, y = build_features(frame, "next_step")
    values = frame[TARGET]
    assert len(X) == 426 and not X.isna().any().any()
    assert X.iloc[0]["lag_1"] == values[5]
    assert X.iloc[0]["lag_3"] == values[3]
    assert X.iloc[0]["rolling_mean_6"] == pytest.approx(values[:6].mean())
    assert y.iloc[0] == values[6]


def test_current_and_future_target_do_not_leak(frame):
    before, _ = build_features(frame, "next_step")
    changed = frame.copy()
    changed.loc[100:, TARGET] = 9999
    after, _ = build_features(changed, "next_step")
    assert before.loc[:100].equals(after.loc[:100])


def test_what_if_works_without_target(frame):
    X, y = build_features(frame.drop(columns=[TARGET]).head(1))
    assert len(X) == 1 and y is None


def test_gap_missing_column_and_bad_mode_rejected(frame):
    with pytest.raises(ValueError):
        build_features(frame.drop(index=50), "next_step")
    with pytest.raises(ValueError):
        build_features(frame.drop(columns=["t1"]))
    with pytest.raises(ValueError):
        build_features(frame, "other")
