"""Summary report and its CSV export (FR-16, docs/alert_log_report_design.md)."""
from datetime import datetime
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.schemas import ReportResponse
from src.backend.app.services import report_service
from src.backend.app.services.measurement_service import NoData

router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = logging.getLogger(__name__)


@router.get("/summary", response_model=ReportResponse,
            responses={200: {"content": {"text/csv": {}}}})
def summary(start: datetime, end: datetime, format: Literal["json", "csv"] = "json",
            session: Session = Depends(get_session)):
    try:
        report = report_service.build_report(session, start, end)
    except NoData as error:
        raise HTTPException(503, "no data loaded; run the ingestion job") from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(422, str(error)) from error
    except SQLAlchemyError as error:
        session.rollback()
        logger.warning("Could not build the report: %s", error)
        raise HTTPException(503, "report storage unavailable") from error
    if format == "json":
        return report
    name = f"energy-report-{start:%Y-%m-%d}-to-{end:%Y-%m-%d}.csv"
    return Response(report_service.report_csv(report), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
