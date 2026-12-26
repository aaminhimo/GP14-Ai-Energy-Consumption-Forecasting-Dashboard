"""Response models."""
from typing import Any

from pydantic import BaseModel


class Stats(BaseModel):
    min: float
    mean: float
    max: float


class SummaryResponse(BaseModel):
    count: int
    summary: dict[str, Stats]


class MeasurementsResponse(SummaryResponse):
    downsampled: bool
    points: list[dict[str, Any]]
