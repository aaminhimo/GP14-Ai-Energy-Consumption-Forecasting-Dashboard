import pytest

from src.backend.app.services.alert_service import Alert, evaluate


@pytest.mark.parametrize("value", [0, 399, 400])
def test_no_alert_at_or_below_threshold(value):
    assert evaluate(value, value, 400) is None


def test_actual_over_threshold():
    assert evaluate(410, 100, 400) == Alert("actual", 410, 400)


def test_predicted_over_threshold():
    assert evaluate(100, 420.5, 400) == Alert("predicted", 420.5, 400)


def test_both_over_gives_one_actual_alert():
    assert evaluate(500, 600, 400) == Alert("actual", 500, 400)


def test_missing_prediction():
    assert evaluate(100, None, 400) is None
    assert evaluate(450, None, 400).kind == "actual"


def test_default_and_custom_threshold():
    assert evaluate(401).threshold_wh == 400
    assert evaluate(401, threshold_wh=500) is None


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf")])
def test_invalid_threshold(bad):
    with pytest.raises(ValueError):
        evaluate(100, threshold_wh=bad)
