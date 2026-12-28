"""Summary report for a period: trends, error values and alerts (FR-16)."""
import csv
from datetime import datetime
import io
from itertools import groupby

from sqlalchemy.orm import Session

from src.backend.app.services import alert_service, comparison_service, measurement_service
from src.ml.model_store import ModelUnavailableError

CSV_HEADER = ["section", "time", "item", "value", "unit"]


def _energy(values: list[float]) -> dict:
    return {
        "total_wh": sum(values), "mean_wh": sum(values) / len(values),
        "min_wh": min(values), "max_wh": max(values),
    }


def _days(rows: list[dict]) -> list[dict]:
    days = []
    for date, readings in groupby(rows, key=lambda row: row["timestamp"].date()):
        values = [row["appliances_wh"] for row in readings]
        energy = _energy(values)
        del energy["min_wh"]
        days.append({"date": date, "readings": len(values), **energy})
    return days


def _errors(session: Session, start: datetime, end: datetime) -> dict:
    """Error values of the comparison. The report still works without a trained model."""
    try:
        result = comparison_service.compare(session, start, end)
    except ModelUnavailableError:
        session.rollback()
        return {"model_version": None, "includes_training_data": None,
                "metrics": comparison_service.calculate_metrics([], [])}
    return {key: result[key] for key in ("model_version", "includes_training_data", "metrics")}


def build_report(session: Session, start: datetime, end: datetime) -> dict:
    rows = measurement_service.fetch(session, start, end, ["appliances_wh"])  # also checks the period
    errors = _errors(session, start, end)
    count, alerts = alert_service.list_alerts(session, start, end, limit=None)
    return {
        "start": start, "end": end, "count": len(rows),
        "energy": _energy([row["appliances_wh"] for row in rows]) if rows else None,
        "days": _days(rows),
        **errors,
        "alerts": {"count": count, "readings": len({alert.reading_ts for alert in alerts}), "items": alerts},
    }


def report_csv(report: dict) -> str:
    """One table with a row per value, so it opens directly in a spreadsheet."""
    def number(value):
        return "" if value is None else round(value, 3)

    rows = [
        ["period", report["start"], "start", "", ""],
        ["period", report["end"], "end", "", ""],
        ["period", "", "readings", report["count"], ""],
    ]
    for item, value in (report["energy"] or {}).items():
        rows.append(["energy", "", item.removesuffix("_wh"), number(value), "Wh"])
    for day in report["days"]:
        for item in ("total_wh", "mean_wh", "max_wh"):
            rows.append(["day", day["date"], item.removesuffix("_wh"), number(day[item]), "Wh"])
    rows.append(["model", "", "version", report["model_version"] or "not available", ""])
    for item, unit in (("mae", "Wh"), ("rmse", "Wh"), ("r2", "")):
        rows.append(["model", "", item, number(report["metrics"][item]), unit])
    rows.append(["alerts", "", "count", report["alerts"]["count"], ""])
    for alert in report["alerts"]["items"]:
        rows.append(["alert", alert.reading_ts, f"{alert.kind} above {alert.threshold_wh:g} Wh",
                     number(alert.value_wh), "Wh"])

    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(CSV_HEADER)
    writer.writerows(rows)
    return text.getvalue()
