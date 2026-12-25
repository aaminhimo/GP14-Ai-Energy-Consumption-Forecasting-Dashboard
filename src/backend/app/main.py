from fastapi import FastAPI

app = FastAPI(title="AI Energy Consumption Forecasting Dashboard")


@app.get("/api/health")
def health():
    # model_loaded becomes real when the prediction service is added (v0.6.0)
    return {"status": "ok", "model_loaded": False}
