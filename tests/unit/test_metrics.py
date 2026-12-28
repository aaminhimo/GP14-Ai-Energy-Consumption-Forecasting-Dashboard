"""Error values of the comparison (FR-10)."""
import json
from datetime import datetime

import pytest

from src.backend.app.services import comparison_service as service


def test_example_worked_out_by_hand():
    # Errors 10, -10, 20 and 0. The mean of the actual values is 100.
    result = service.calculate_metrics([60, 80, 120, 140], [50, 90, 100, 140])
    assert result["mae"] == pytest.approx(10)                 # 40 / 4
    assert result["rmse"] == pytest.approx(150 ** 0.5)        # sqrt(600 / 4)
    assert result["r2"] == pytest.approx(1 - 600 / 4000)      # 0.85


def test_r2_is_negative_when_worse_than_the_mean():
    assert service.calculate_metrics([50, 60], [60, 50])["r2"] == pytest.approx(-3)


@pytest.mark.parametrize("actual, predicted, mae, rmse", [
    ([50], [40], 10, 10),
    ([50, 50], [40, 80], 20, 500 ** 0.5),
])
def test_r2_is_none_when_it_cannot_be_calculated(actual, predicted, mae, rmse):
    result = service.calculate_metrics(actual, predicted)
    assert result == {"mae": pytest.approx(mae), "rmse": pytest.approx(rmse), "r2": None}


def test_no_readings():
    assert service.calculate_metrics([], []) == {"mae": None, "rmse": None, "r2": None}


def test_start_of_unseen_data(tmp_path, monkeypatch):
    report = tmp_path / "metrics.json"
    monkeypatch.setattr(service, "METRICS_PATH", report)
    assert service.unseen_data_start("v1") is None  # no file
    report.write_text(json.dumps({
        "version": "v1", "chronological_periods": {"test": ["2016-05-07 04:40:00", "2016-05-27 18:00:00"]},
    }), encoding="utf-8")
    assert service.unseen_data_start("v1") == datetime(2016, 5, 7, 4, 40)
    assert service.unseen_data_start("v2") is None  # report of another model
