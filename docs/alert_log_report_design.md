# Alert log and report design (v0.9.0)

Owner: Amin Himo. Requirements: FR-14, FR-15, FR-16, NFR-03. Use case: UC-07. Related: SD-05, ERD `alerts`.
Uses: [alert rules](alert_rules.md), [replay backend](replay_backend_design.md), [comparison](comparison_design.md), [measurements API](measurements_api_design.md).

**Question this version answers:** can managers be warned and get a report?

## Alert log (FR-14, FR-15)
- Alerts are created only during a replay. The rules in [alert_rules.md](alert_rules.md) decide when.
- The alert is stored in the same transaction as the prediction and the new replay position. If any of them fails, nothing is stored.
- One prediction has at most one alert (`prediction_id` is unique).
- Replaying the same period again is a new replay, so its alerts are logged again with the new replay number.

### `GET /api/alerts`
| Parameter | Rule |
|---|---|
| `start`, `end` | Optional period of the readings, without a time zone. `start` must be before `end`. |
| `limit` | 1 to 1000, default 100 |
| `offset` | 0 or more, default 0 |

Returns the newest reading first. `count` is the number of all matching alerts, not only this page.

```json
{"count": 1, "alerts": [{"id": 1, "replay_session_id": 1, "prediction_id": 9,
  "reading_ts": "2016-05-21T09:40:00", "kind": "actual", "value_wh": 790.0,
  "threshold_wh": 400.0, "created_at": "2026-12-29T10:00:00"}]}
```

## Report (FR-16)
### `GET /api/reports/summary?start&end&format=json|csv`
| Part | Content | Source |
|---|---|---|
| Energy | Number of readings; total, mean, lowest and highest Wh | `measurements` |
| Days | Total, mean and highest Wh for each day | `measurements` |
| Errors | MAE, RMSE, R², model version, and whether the period includes training data | Comparison service (v0.7.0) |
| Alerts | Number of alerts, number of different readings, and each alert | Alert log |

- Without a trained model the report still works, and the error values are empty.
- `format=csv` returns the same report as a file named `energy-report-<start>-to-<end>.csv`.
- The CSV file has one row per value, with the columns `section`, `time`, `item`, `value` and `unit`.
- Like the comparison, a report can store missing predictions for its period.

## Errors
| Case | Response |
|---|---|
| Invalid date, period, format, limit or offset | `422` with the reason |
| Period outside the data (report) | `422` |
| No data has been loaded (report) | `503` |
| Database cannot be read or written | `503` |

## Pages
| Page | Content |
|---|---|
| Alerts (`alerts.html`) | Optional period; table with time, kind, value, threshold and replay number; "Show more" after 100 alerts; a message when the log is empty |
| Reports (`reports.html`) | Period; energy table; bar chart of energy per day; error table; the newest 20 alerts; Export CSV |

## Files
| File | Purpose |
|---|---|
| `src/backend/app/models.py` | `Alert`, as in the ERD |
| `src/backend/app/services/alert_service.py` | Store and list alerts |
| `src/backend/app/services/replay_service.py` | Store the alert of a replayed reading |
| `src/backend/app/services/report_service.py` | Build the report and its CSV text |
| `src/backend/app/api/alerts.py`, `api/reports.py` | The two endpoints |
| `src/frontend/alerts.*`, `reports.*` | The two pages |

## Test plan
| Test | File | Expected result | Requirement |
|---|---|---|---|
| Replay with readings above and below the threshold | `tests/integration/test_alerts_api.py` | One stored alert for each reading above it, equal to what the replay returned | FR-14, FR-15 |
| Alert cannot be stored | `tests/integration/test_alerts_api.py` | No prediction, no new position; the same reading can be requested again | NFR-03 |
| Period, limit and offset | `tests/integration/test_alerts_api.py` | Only matching alerts, newest first | FR-15 |
| Report for two days worked out by hand | `tests/integration/test_reports_api.py` | Same totals, means, days and alerts | FR-16 |
| CSV export | `tests/integration/test_reports_api.py` | Same values as the JSON report | FR-16 |
| No model | `tests/integration/test_reports_api.py` | Report without error values | FR-16 |
| Invalid requests, no data | both files | `422`, `503` | NFR-03 |
| Alerts page | `tests/system/test_alerts_page.py` | The table matches the API; clear messages | FR-15 |
| Reports page, download the CSV file | `tests/system/test_reports_page.py` | Tables, chart and file match the API; clear messages | FR-16 |

## Done when
- A reading above the threshold creates one alert, and the log shows it.
- The report shows trends, error values and alerts, and exports as CSV.
- All the tests above pass, and all earlier tests still pass.
