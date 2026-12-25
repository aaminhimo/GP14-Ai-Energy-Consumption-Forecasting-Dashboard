"""ORM tables (see uml/data/erd.mmd)."""
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from src.backend.app.db import Base


class Measurement(Base):
    """One 10-minute reading."""

    __tablename__ = "measurements"

    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(unique=True, index=True)
    appliances_wh: Mapped[int]
    lights_wh: Mapped[int]
    t1: Mapped[float]
    rh_1: Mapped[float]
    t2: Mapped[float]
    rh_2: Mapped[float]
    t3: Mapped[float]
    rh_3: Mapped[float]
    t4: Mapped[float]
    rh_4: Mapped[float]
    t5: Mapped[float]
    rh_5: Mapped[float]
    t6: Mapped[float]
    rh_6: Mapped[float]
    t7: Mapped[float]
    rh_7: Mapped[float]
    t8: Mapped[float]
    rh_8: Mapped[float]
    t9: Mapped[float]
    rh_9: Mapped[float]
    t_out: Mapped[float]
    press_mm_hg: Mapped[float]
    rh_out: Mapped[float]
    windspeed: Mapped[float]
    visibility: Mapped[float]
    tdewpoint: Mapped[float]
