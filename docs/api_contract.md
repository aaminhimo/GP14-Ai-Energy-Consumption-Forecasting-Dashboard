# Page layout and replay API

Status: **proposed**, not yet agreed by Amin and Kareem.

## Pages
History, Comparison, What-if, Replay, Alerts, Reports, with one top navigation bar.
Plain HTML, CSS and JavaScript with Plotly.js in `src/frontend/`, served by FastAPI.
One `.html` and `.js` file per page, shared `style.css` and navigation (Kareem builds these).

## Replay API (SD-05)
| Request | Body | Success |
|---|---|---|
| `POST /api/replay` | `{"start_ts": "2016-05-01T00:00:00", "speed": 60, "threshold_wh": 400}` | `201 {"session_id": 1}` |
| `GET /api/replay/{id}/next` | none | `200`, see below |
| `PATCH /api/replay/{id}` | `{"status": "agreed by Amin and wadi"}` (or `running`, `finished` to stop) | `200` |

```json
{"finished": false,
 "reading": {"ts": "2016-05-01T00:10:00", "appliances_wh": 430},
 "predicted_wh": 390.5,
 "alert": {"kind": "actual", "value_wh": 430, "threshold_wh": 400}}
```

`alert` is `null` when there is none. At the end of the data: `{"finished": true}`.
Errors: `404` unknown session, `409` next while not running, `422` bad input, `503` model missing.
The page calls `/next` every `600 / speed` seconds.

Alerts come from `alert_service.evaluate(actual_wh, predicted_wh, threshold_wh)`.
