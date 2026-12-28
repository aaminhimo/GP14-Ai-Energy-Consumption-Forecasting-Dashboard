"""Request and response models."""
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator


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


# Finite numeric values only (no strings, booleans, NaN or infinity).
ConditionValue = Annotated[FiniteFloat, Field(strict=True)]


class Conditions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lights_wh: Annotated[ConditionValue, Field(ge=0)]
    t1: ConditionValue
    rh_1: ConditionValue
    t2: ConditionValue
    rh_2: ConditionValue
    t3: ConditionValue
    rh_3: ConditionValue
    t4: ConditionValue
    rh_4: ConditionValue
    t5: ConditionValue
    rh_5: ConditionValue
    t6: ConditionValue
    rh_6: ConditionValue
    t7: ConditionValue
    rh_7: ConditionValue
    t8: ConditionValue
    rh_8: ConditionValue
    t9: ConditionValue
    rh_9: ConditionValue
    t_out: ConditionValue
    press_mm_hg: ConditionValue
    rh_out: ConditionValue
    windspeed: ConditionValue
    visibility: ConditionValue
    tdewpoint: ConditionValue


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    conditions: Conditions

    @field_validator("timestamp", mode="before")
    @classmethod
    def require_date_and_time(cls, value):
        if isinstance(value, datetime):
            return value
        if not isinstance(value, str) or not ("T" in value or " " in value):
            raise ValueError("timestamp must be an ISO date and time")
        return value

    @field_validator("timestamp")
    @classmethod
    def require_dataset_clock(cls, value):
        if value.tzinfo is not None:
            raise ValueError("timestamp must be timezone-naive (dataset clock)")
        return value


class PredictionResponse(BaseModel):
    predicted_wh: float
    unit: str = "Wh"
    model_version: str


class PredictionRecord(BaseModel):
    id: int
    measurement_id: int | None
    model_run_id: int
    model_run_version: str
    model_version: str
    source: str
    input_features: dict[str, Any]
    predicted_wh: float
    created_at: datetime


class ComparisonMetrics(BaseModel):
    mae: float | None
    rmse: float | None
    r2: float | None


class ComparisonPoint(BaseModel):
    timestamp: datetime
    actual_wh: float
    predicted_wh: float


class CompareResponse(BaseModel):
    count: int
    downsampled: bool
    model_version: str
    includes_training_data: bool | None  # None when the training period is not known
    metrics: ComparisonMetrics
    points: list[ComparisonPoint]


class ReplayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_ts: datetime
    speed: Annotated[int, Field(strict=True, ge=1, le=600)] = 60
    threshold_wh: Annotated[ConditionValue, Field(gt=0)] | None = None  # None: the default threshold


class ReplayCreated(BaseModel):
    session_id: int


class ReplayStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["running", "paused", "finished"]


class ReplayStatus(ReplayCreated):
    status: str


class ReplayReading(BaseModel):
    ts: datetime
    appliances_wh: int


class ReplayAlert(BaseModel):
    kind: str
    value_wh: float
    threshold_wh: float


class ReplayStep(BaseModel):
    """The next reading, or only `finished` at the end of the data."""

    finished: bool
    reading: ReplayReading | None = None
    predicted_wh: float | None = None
    alert: ReplayAlert | None = None


class AlertRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    replay_session_id: int
    prediction_id: int
    reading_ts: datetime
    kind: str
    value_wh: float
    threshold_wh: float
    created_at: datetime


class AlertLog(BaseModel):
    count: int  # all matching alerts, not only this page
    alerts: list[AlertRecord]


class ReportEnergy(BaseModel):
    total_wh: float
    mean_wh: float
    min_wh: float
    max_wh: float


class ReportDay(BaseModel):
    date: date
    readings: int
    total_wh: float
    mean_wh: float
    max_wh: float


class ReportAlerts(BaseModel):
    count: int
    readings: int  # different readings; replaying a period twice logs its alerts twice
    items: list[AlertRecord]


class ReportResponse(BaseModel):
    start: datetime
    end: datetime
    count: int
    energy: ReportEnergy | None  # None when the period has no readings
    days: list[ReportDay]
    model_version: str | None  # None when no trained model is available
    includes_training_data: bool | None
    metrics: ComparisonMetrics
    alerts: ReportAlerts
