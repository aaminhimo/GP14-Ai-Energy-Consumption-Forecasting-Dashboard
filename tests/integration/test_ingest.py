import zipfile
from pathlib import Path

import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from src.backend.app.db import make_engine
from src.backend.app.models import Measurement
from src.backend.ingest.download import DatasetDownloader
from src.backend.ingest.loader import IngestionJob

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"


@pytest.fixture
def engine(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    yield engine
    engine.dispose()


def count(engine):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(Measurement))


def test_load_then_rerun_adds_no_duplicates(engine):
    first = IngestionJob(SAMPLE, engine).run()
    second = IngestionJob(SAMPLE, engine).run()
    assert (first.rows_inserted, second.rows_inserted) == (432, 0)
    assert second.duplicates_skipped == 432
    assert count(engine) == 432


def test_partial_load_adds_only_new_rows(engine, tmp_path):
    part = tmp_path / "part.csv"
    part.write_text("".join(SAMPLE.read_text().splitlines(True)[:101]))
    IngestionJob(part, engine).run()
    assert IngestionJob(SAMPLE, engine).run().rows_inserted == 332


def test_bad_file_writes_nothing(engine, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,Appliances\n2016-01-11 17:00:00,60\n")
    with pytest.raises(ValueError):
        IngestionJob(bad, engine).run()
    assert not inspect(engine).has_table("measurements")


def test_downloader_extracts_csv(tmp_path):
    archive = tmp_path / "data.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.write(SAMPLE, "energydata_complete.csv")
    path = DatasetDownloader(archive.as_uri(), tmp_path / "raw").download()
    assert path.read_bytes() == SAMPLE.read_bytes()
