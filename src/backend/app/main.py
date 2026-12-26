from fastapi import FastAPI

from src.backend.app.api import measurements

app = FastAPI(title="AI Energy Consumption Forecasting Dashboard")
app.include_router(measurements.router)


@app.get("/api/health")
def health():
    # model_loaded becomes real when the prediction service is added (v0.6.0)
    return {"status": "ok", "model_loaded": False}
