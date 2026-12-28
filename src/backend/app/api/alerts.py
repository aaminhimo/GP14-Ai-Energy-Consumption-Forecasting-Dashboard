"""Alert log endpoint (FR-15, docs/alert_log_report_design.md)."""
from datetime import datetime
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.schemas import AlertLog
from src.backend.app.services import alert_service

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
logger = logging.getLogger(__name__)


@router.get("", response_model=AlertLog)
def alerts(start: datetime | None = None, end: datetime | None = None,
           limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0, le=2**63 - 1),
           session: Session = Depends(get_session)):
    try:
        count, rows = alert_service.list_alerts(session, start, end, limit, offset)
        return {"count": count, "alerts": rows}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except SQLAlchemyError as error:
        logger.warning("Could not read alerts: %s", error)
        raise HTTPException(503, "alert storage unavailable") from error
