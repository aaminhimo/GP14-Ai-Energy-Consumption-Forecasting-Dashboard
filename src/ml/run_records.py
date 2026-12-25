"""Model-run records matching uml/data/erd.mmd."""
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column, Session

from src.backend.app.db import Base


class ModelRun(Base):
    __tablename__ = "model_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(unique=True)
    algorithm: Mapped[str]
    trained_at: Mapped[datetime]
    val_mae: Mapped[float]
    test_mae: Mapped[float]
    test_rmse: Mapped[float]
    test_r2: Mapped[float]
    artifact_path: Mapped[str]


def save_model_runs(engine, run_versions, reports, artifact_path, trained_at):
    """One row per mode, because the ERD has a single set of metrics per row."""
    ModelRun.__table__.create(engine, checkfirst=True)
    with Session(engine) as session:
        for mode, report in reports.items():
            session.add(ModelRun(
                version=run_versions[mode],
                algorithm=report["selected_algorithm"],
                trained_at=trained_at,
                val_mae=report["validation"]["mae"],
                test_mae=report["test"]["mae"],
                test_rmse=report["test"]["rmse"],
                test_r2=report["test"]["r2"],
                artifact_path=artifact_path,
            ))
        session.commit()
