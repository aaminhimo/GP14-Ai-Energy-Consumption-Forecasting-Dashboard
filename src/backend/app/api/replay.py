"""Simulated live replay (SD-05, docs/api_contract.md)."""
from contextlib import contextmanager
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.schemas import (
    ReplayCreated, ReplayRequest, ReplayStatus, ReplayStatusRequest, ReplayStep,
)
from src.backend.app.services import replay_service
from src.backend.app.services.measurement_service import NoData
from src.ml.model_store import ModelUnavailableError

router = APIRouter(prefix="/api/replay", tags=["replay"])
logger = logging.getLogger(__name__)
ReplayId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@contextmanager
def _errors(session: Session):
    """Undo unfinished changes and turn service errors into the agreed responses."""
    try:
        yield
    except Exception as error:
        session.rollback()
        if isinstance(error, replay_service.UnknownSession):
            raise HTTPException(404, "replay session not found") from error
        if isinstance(error, replay_service.SessionConflict):
            raise HTTPException(409, str(error)) from error
        if isinstance(error, NoData):
            raise HTTPException(503, "no data loaded; run the ingestion job") from error
        if isinstance(error, ModelUnavailableError):
            raise HTTPException(503, str(error)) from error
        if isinstance(error, SQLAlchemyError):
            logger.warning("Replay storage failed: %s", error)
            raise HTTPException(503, "replay storage unavailable") from error
        if isinstance(error, ValueError):
            raise HTTPException(422, str(error)) from error
        raise


@router.post("", status_code=201, response_model=ReplayCreated)
def start(request: ReplayRequest, session: Session = Depends(get_session)):
    with _errors(session):
        return {"session_id": replay_service.start(
            session, request.start_ts, request.speed, request.threshold_wh)}


@router.get("/{replay_id}/next", response_model=ReplayStep, response_model_exclude_unset=True)
def next_reading(replay_id: ReplayId, session: Session = Depends(get_session)):
    with _errors(session):
        return replay_service.next_reading(session, replay_id)


@router.patch("/{replay_id}", response_model=ReplayStatus)
def change_status(replay_id: ReplayId, request: ReplayStatusRequest,
                  session: Session = Depends(get_session)):
    with _errors(session):
        return {"session_id": replay_id,
                "status": replay_service.change_status(session, replay_id, request.status)}
