from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from src.backend.app.api import measurements, predictions
from src.backend.app.db import Base
from src.ml.model_store import MODEL_PATH, model_store

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    model_store.load(MODEL_PATH)
    try:
        # Register existing tables and create missing tables without deleting data.
        Base.metadata.create_all(measurements.get_engine())
    except SQLAlchemyError as error:
        logger.warning("Database initialization failed: %s", error)
    try:
        yield
    finally:
        model_store.clear()


app = FastAPI(title="AI Energy Consumption Forecasting Dashboard", lifespan=lifespan)
app.include_router(measurements.router)
app.include_router(predictions.router)


@app.exception_handler(RequestValidationError)
async def request_validation_error(request: Request, error: RequestValidationError):
    if request.url.path == "/api/predict":
        # Avoid echoing unserializable input (such as NaN) in error responses.
        detail = [
            {"loc": entry["loc"], "msg": entry["msg"], "type": entry["type"]}
            for entry in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detail})
    return await request_validation_exception_handler(request, error)


@app.get("/api/health")
def health():
    return {"status": "ok", "model_loaded": model_store.is_loaded()}
