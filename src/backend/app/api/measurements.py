"""Historical data endpoints (SD-02)."""
from datetime import datetime
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.backend.app.db import make_engine
from src.backend.app.schemas import MeasurementsResponse, SummaryResponse
from src.backend.app.services import measurement_service as service

router = APIRouter(prefix="/api/measurements", tags=["measurements"])


@lru_cache
def get_engine():
    return make_engine()


def get_session():
    with Session(get_engine()) as session:
        yield session


def _load(session, start, end, fields):
    try:
        names = service.parse_fields(fields)
        return names, service.fetch(session, start, end, names)
    except ValueError as error:
        raise HTTPException(422, str(error))
    except service.NoData:
        raise HTTPException(503, "no data loaded; run the ingestion job")


@router.get("", response_model=MeasurementsResponse)
def measurements(start: datetime, end: datetime, fields: str | None = None,
                 session: Session = Depends(get_session)):
    names, rows = _load(session, start, end, fields)
    points = service.downsample(rows)
    return {
        "count": len(rows),
        "downsampled": len(points) < len(rows),
        "points": points,
        "summary": service.summarise(rows, names),
    }


@router.get("/summary", response_model=SummaryResponse)
def summary(start: datetime, end: datetime, fields: str | None = None,
            session: Session = Depends(get_session)):
    names, rows = _load(session, start, end, fields)
    return {"count": len(rows), "summary": service.summarise(rows, names)}
