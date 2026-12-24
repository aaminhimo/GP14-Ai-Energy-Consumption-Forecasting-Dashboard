"""Validate the CSV and load it into the database (FR-01, SD-01).

Usage: python -m src.backend.ingest.loader [--csv PATH]
"""
import argparse
import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from src.backend.app.db import Base, make_engine
from src.backend.app.models import Measurement
from src.backend.ingest.download import DatasetDownloader

ROOM_COLUMNS = [f"{kind}{i}" for i in range(1, 10) for kind in ("T", "RH_")]
NUMERIC_COLUMNS = [
    "Appliances", "lights", *ROOM_COLUMNS,
    "T_out", "Press_mm_hg", "RH_out", "Windspeed", "Visibility", "Tdewpoint",
]
INTEGER_COLUMNS = ["Appliances", "lights"]
DROPPED_COLUMNS = ["rv1", "rv2"]
EXPECTED_COLUMNS = ["date", *NUMERIC_COLUMNS, *DROPPED_COLUMNS]  # 29
RENAMES = {"date": "timestamp", "Appliances": "appliances_wh", "lights": "lights_wh"}


@dataclass
class ValidationResult:
    is_valid: bool
    row_count: int
    errors: list[str] = field(default_factory=list)
    data: pd.DataFrame | None = None


@dataclass
class IngestionSummary:
    rows_read: int
    rows_inserted: int
    duplicates_skipped: int
    first_timestamp: datetime
    last_timestamp: datetime


class CsvValidator:
    """Any error rejects the whole file, so a bad file writes nothing."""

    def validate(self, frame: pd.DataFrame) -> ValidationResult:
        rows = len(frame)
        missing = [c for c in EXPECTED_COLUMNS if c not in frame.columns]
        extra = [c for c in frame.columns if c not in EXPECTED_COLUMNS]
        if missing or extra:
            errors = []
            if missing:
                errors.append(f"missing columns: {missing}")
            if extra:
                errors.append(f"unexpected columns: {extra}")
            return ValidationResult(False, rows, errors)
        if rows == 0:
            return ValidationResult(False, 0, ["file has no data rows"])

        errors = []
        data = pd.DataFrame()
        data["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
        if data["date"].isna().any():
            errors.append(f"unparseable timestamps: {int(data['date'].isna().sum())}")
        duplicated = int(data["date"].dropna().duplicated().sum())
        if duplicated:
            errors.append(f"duplicate timestamps: {duplicated}")

        for column in NUMERIC_COLUMNS:
            values = pd.to_numeric(frame[column], errors="coerce")
            bad = int((~np.isfinite(values)).sum())
            if bad:
                errors.append(f"{column}: {bad} missing or non-numeric values")
            elif column in INTEGER_COLUMNS and (values % 1 != 0).any():
                errors.append(f"{column}: values must be whole numbers")
            data[column] = values

        if errors:
            return ValidationResult(False, rows, errors)
        data = data.astype({c: int for c in INTEGER_COLUMNS})
        data = data.rename(columns=RENAMES)
        data.columns = [c.lower() for c in data.columns]
        return ValidationResult(True, rows, data=data.sort_values("timestamp"))


class IngestionJob:
    def __init__(self, csv_path=None, engine=None):
        self.csv_path = Path(csv_path) if csv_path else None
        self.engine = engine or make_engine()

    def run(self) -> IngestionSummary:
        path = self.csv_path or DatasetDownloader().download()
        result = CsvValidator().validate(pd.read_csv(path, dtype=str))
        if not result.is_valid:
            raise ValueError("Invalid dataset: " + "; ".join(result.errors))
        records = result.data.to_dict("records")
        for record in records:
            record["timestamp"] = record["timestamp"].to_pydatetime()
        inserted = self._insert_new_rows(records)
        return IngestionSummary(
            rows_read=result.row_count,
            rows_inserted=inserted,
            duplicates_skipped=result.row_count - inserted,
            first_timestamp=records[0]["timestamp"],
            last_timestamp=records[-1]["timestamp"],
        )

    def _insert_new_rows(self, records: list[dict]) -> int:
        Base.metadata.create_all(self.engine)
        with Session(self.engine) as session, session.begin():
            existing = set(session.scalars(select(Measurement.timestamp)))
            new = [r for r in records if r["timestamp"] not in existing]
            if new:
                session.execute(insert(Measurement), new)
        return len(new)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Load the energy dataset into the database.")
    parser.add_argument("--csv", help="CSV file to load (default: download to data/raw/)")
    args = parser.parse_args(argv)
    try:
        summary = IngestionJob(args.csv).run()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        print(f"Ingestion failed: {error}", file=sys.stderr)
        return 1
    print(
        f"Read {summary.rows_read}, inserted {summary.rows_inserted}, "
        f"skipped {summary.duplicates_skipped} "
        f"({summary.first_timestamp} to {summary.last_timestamp})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
