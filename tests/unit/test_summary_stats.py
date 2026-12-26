from src.backend.app.services.measurement_service import downsample, summarise


def test_summary():
    rows = [{"t1": 1.0}, {"t1": 2.0}, {"t1": 6.0}]
    assert summarise(rows, ["t1"]) == {"t1": {"min": 1.0, "mean": 3.0, "max": 6.0}}
    assert summarise([], ["t1"]) == {}


def test_downsample_keeps_ends_and_limit():
    rows = [{"i": i} for i in range(12000)]
    result = downsample(rows)
    assert len(result) == 5000
    assert (result[0]["i"], result[-1]["i"]) == (0, 11999)
    assert len({r["i"] for r in result}) == 5000
    assert downsample(rows[:10]) == rows[:10]
