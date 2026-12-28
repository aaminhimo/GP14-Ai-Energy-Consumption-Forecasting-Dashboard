"""Comparison of actual and predicted energy (SD-04)."""
from datetime import datetime
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.schemas import CompareResponse
from src.backend.app.services import comparison_service
from src.backend.app.services.measurement_service import NoData
from src.ml.model_store import ModelUnavailableError

router = APIRouter(prefix="/api/compare", tags=["comparison"])
logger = logging.getLogger(__name__)


@router.get("", response_model=CompareResponse)
def compare(start: datetime, end: datetime, session: Session = Depends(get_session)):
    try:
        return comparison_service.compare(session, start, end)
    except NoData as error:
        raise HTTPException(503, "no data loaded; run the ingestion job") from error
    except ModelUnavailableError as error:
        session.rollback()
        raise HTTPException(503, str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(422, str(error)) from error
    except SQLAlchemyError as error:
        session.rollback()
        logger.warning("Could not read or store predictions: %s", error)
        raise HTTPException(503, "prediction storage unavailable") from error
