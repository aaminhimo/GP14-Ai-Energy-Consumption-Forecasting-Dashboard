# Alert rules design (v0.9.0, FR-14)

## Rules
| ID | Rule |
|---|---|
| AR-01 | An alert is raised when actual or predicted energy is strictly greater than the threshold. |
| AR-02 | The threshold is in Wh, defaults to 400, and can be set with `ALERT_THRESHOLD_WH` or per replay session (`threshold_wh`). |
| AR-03 | One reading creates at most one alert. If both values exceed, `kind` is `actual`; otherwise it names the value that exceeded. |
| AR-04 | A missing prediction is ignored; the actual value is still checked. |
| AR-05 | A threshold that is zero, negative or not a finite number is rejected. |

## Interface (`services/alert_service.py`)
`evaluate(actual_wh, predicted_wh=None, threshold_wh=None)` returns `None` or an `Alert` with `kind`, `value_wh`, `threshold_wh`.
Saving alerts, the alert log and the report are in [alert_log_report_design.md](alert_log_report_design.md).

## Test plan (`tests/unit/test_alert_rules.py`)
Below and exactly at the threshold (no alert); actual over; predicted over; both over; missing prediction; custom and default threshold; invalid threshold.
