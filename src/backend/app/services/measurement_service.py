"""Query, summarise and downsample measurements (FR-02, FR-04, NFR-01)."""
from datetime import datetime

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from src.backend.app.models import Measurement

FIELDS = [c.name for c in Measurement.__table__.columns if c.name not in ("id", "timestamp")]
ALIASES = {"appliances": "appliances_wh", "lights": "lights_wh"}
MAX_POINTS = 5000


class NoData(Exception):
    pass


def parse_fields(text: str | None) -> list[str]:
    if not text:
        return list(FIELDS)
    names = [part.strip().lower() for part in text.split(",") if part.strip()]
    names = list(dict.fromkeys(ALIASES.get(n, n) for n in names))
    unknown = [n for n in names if n not in FIELDS]
    if unknown or not names:
        raise ValueError(f"unknown fields: {unknown}; choose from {FIELDS}")
    return names


def fetch(session: Session, start: datetime, end: datetime, fields: list[str]) -> list[dict]:
    if start.tzinfo or end.tzinfo:
        raise ValueError("use timestamps without a time zone")
    if start >= end:
        raise ValueError("start must be before end")
    if not inspect(session.get_bind()).has_table(Measurement.__tablename__):
        raise NoData()
    first, last = session.execute(
        select(func.min(Measurement.timestamp), func.max(Measurement.timestamp))
    ).one()
    if first is None:
        raise NoData()
    if end < first or start > last:
        raise ValueError(f"range is outside the data ({first} to {last})")
    query = (
        select(Measurement.timestamp, *(getattr(Measurement, f) for f in fields))
        .where(Measurement.timestamp.between(start, end))
        .order_by(Measurement.timestamp)
    )
    return [dict(row) for row in session.execute(query).mappings()]


def summarise(rows: list[dict], fields: list[str]) -> dict:
    if not rows:
        return {}
    result = {}
    for field in fields:
        values = [row[field] for row in rows]
        result[field] = {"min": min(values), "mean": sum(values) / len(values), "max": max(values)}
    return result


def downsample(rows: list[dict], limit: int = MAX_POINTS) -> list[dict]:
    """Keep evenly spaced rows, including the first and last. limit must be at least 2."""
    if len(rows) <= limit:
        return rows
    step = (len(rows) - 1) / (limit - 1)
    return [rows[round(i * step)] for i in range(limit)]
