"""What-if prediction and stored-prediction HTTP endpoints (SD-03)."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.schemas import PredictionRecord, PredictionRequest, PredictionResponse
from src.backend.app.services import prediction_service as service
from src.ml.model_store import ModelUnavailableError

router = APIRouter(tags=["predictions"])
logger = logging.getLogger(__name__)


@router.post("/api/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest, session: Session = Depends(get_session)):
    try:
        result = service.predict_what_if(request.timestamp, request.conditions.model_dump())
        service.save_predictions(session, [result], "whatif")
        session.commit()
        return {"predicted_wh": result.predicted_wh, "unit": "Wh", "model_version": result.model_version}
    except ModelUnavailableError as error:
        session.rollback()
        raise HTTPException(503, str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(422, str(error)) from error
    except SQLAlchemyError as error:
        session.rollback()
        logger.warning("Could not save prediction: %s", error)
        raise HTTPException(503, "prediction storage unavailable") from error


@router.get("/api/predictions", response_model=list[PredictionRecord])
def predictions(limit: int = Query(100, ge=1, le=1000),
                offset: int = Query(0, ge=0),
                session: Session = Depends(get_session)):
    try:
        return service.list_predictions(session, limit, offset)
    except SQLAlchemyError as error:
        logger.warning("Could not list predictions: %s", error)
        raise HTTPException(503, "prediction storage unavailable") from error


@router.get("/api/predictions/{prediction_id}", response_model=PredictionRecord)
def prediction(prediction_id: int = Path(..., ge=1), session: Session = Depends(get_session)):
    try:
        result = service.get_prediction(session, prediction_id)
    except SQLAlchemyError as error:
        logger.warning("Could not retrieve prediction: %s", error)
        raise HTTPException(503, "prediction storage unavailable") from error
    if result is None:
        raise HTTPException(404, "prediction not found")
    return result
