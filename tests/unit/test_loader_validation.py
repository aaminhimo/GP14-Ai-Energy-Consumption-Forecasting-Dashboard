from pathlib import Path

import pandas as pd
import pytest

from src.backend.ingest.loader import CsvValidator

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"


@pytest.fixture
def frame():
    return pd.read_csv(SAMPLE, dtype=str)


def test_sample_is_valid_and_random_columns_dropped(frame):
    result = CsvValidator().validate(frame)
    assert result.is_valid and result.row_count == 432
    assert len(result.data.columns) == 27  # timestamp + 26
    assert not {"rv1", "rv2"} & set(result.data.columns)


@pytest.mark.parametrize("column,value", [
    ("date", "not a date"),
    ("T1", "abc"),
    ("T1", None),
    ("T1", "inf"),
    ("Appliances", "10.5"),
])
def test_bad_value_rejects_file(frame, column, value):
    frame.loc[3, column] = value
    assert not CsvValidator().validate(frame).is_valid


def test_missing_column_rejected(frame):
    result = CsvValidator().validate(frame.drop(columns=["T_out"]))
    assert not result.is_valid and "T_out" in result.errors[0]


def test_extra_column_rejected(frame):
    assert not CsvValidator().validate(frame.assign(extra="1")).is_valid


def test_duplicate_timestamp_rejected(frame):
    frame.loc[1, "date"] = frame.loc[0, "date"]
    assert not CsvValidator().validate(frame).is_valid


def test_empty_file_rejected(frame):
    assert not CsvValidator().validate(frame.iloc[0:0]).is_valid
