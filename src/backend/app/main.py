from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from src.backend.app import config
from src.backend.app.api import measurements

app = FastAPI(title="AI Energy Consumption Forecasting Dashboard")
app.include_router(measurements.router)


@app.get("/api/health")
def health():
    # model_loaded becomes real when the prediction service is added (v0.6.0)
    return {"status": "ok", "model_loaded": False}


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/history.html")


# Dashboard pages. Keep this last: it matches every address not handled above.
app.mount("/", StaticFiles(directory=config.ROOT / "src" / "frontend"), name="frontend")
