# v0.8.0 Replay backend design

Owner: Kareem Qasmiya. Requirements: FR-12, FR-13, NFR-03. Related: UC-06, SD-05.
Uses: [replay API contract](api_contract.md), [what-if and replay screens](whatif_replay_design.md), [prediction service](prediction_api_design.md), [alert rules](alert_rules.md).

**Question this version answers:** does the system work on a live-like stream of readings?

## Scope
In this document: the replay API and service, and the `replay_sessions` table.
Not in this document: the Replay page (Amin, [design](whatif_replay_design.md)), and saving and listing alerts (Amin, v0.9.0).

## Requirement specifications

### FR-12 Simulated live replay
| Field | Specification |
|---|---|
| **Function** | Replay historical readings as if they were arriving live |
| **Description** | Returns one reading at a time from a chosen start time. The replay can be paused, resumed and stopped. |
| **Inputs** | Start time, speed, alert threshold, and later a new status |
| **Source** | Building Manager (settings); measurements |
| **Outputs** | Session number, then the next reading for each request |
| **Destination** | Replay page |
| **Action** | Create a session, return the first reading after its position, and move the position forward. Change the status on pause, resume or stop. |
| **Requires** | `measurements` and `replay_sessions` tables |
| **Precondition** | The dataset has been loaded (UC-01) and a trained model is available (UC-02) |
| **Postcondition** | The session is running, paused or finished, and its position is stored |
| **Side effects** | A replay session is stored |

### FR-13 Next-step prediction during replay
| Field | Specification |
|---|---|
| **Function** | Predict the energy use of each replayed reading |
| **Description** | Returns a next-step prediction together with the actual value, so the live chart can show both |
| **Inputs** | The reading and the six readings before it |
| **Source** | Measurements |
| **Outputs** | Predicted energy (Wh), and an alert if a value is above the threshold |
| **Destination** | Replay page; `predictions` table |
| **Action** | Call the prediction service, store the prediction and check the alert rules |
| **Requires** | Prediction service (v0.6.0), `alert_service.evaluate` |
| **Precondition** | The session is running and a trained model is available |
| **Postcondition** | The prediction and the new position are stored together |
| **Side effects** | A prediction is stored with the source `replay` |

## Models
| Model | File |
|---|---|
| Sequence diagram SD-05 | [`uml/sequence/seq_replay_alerts.mmd`](../uml/sequence/seq_replay_alerts.mmd) |
| Session states | [`uml/state/state_replay.mmd`](../uml/state/state_replay.mmd) |
| `replay_sessions` table | [`uml/data/erd.mmd`](../uml/data/erd.mmd) |

## API rules
The requests and responses are those of the [contract](api_contract.md). These rules add the details it leaves open.

### `POST /api/replay`
| Field | Rule |
|---|---|
| `start_ts` | Required, without a time zone. From 2016-01-11 17:50, because a prediction needs six earlier readings, and before the last reading (2016-05-27 18:00). Both limits are read from the data. |
| `speed` | Whole number from 1 to 600, default 60. At 600 the page asks for one reading per second. |
| `threshold_wh` | Above 0, default `ALERT_THRESHOLD_WH` (400) |

The first reading returned is the first one **after** `start_ts`, as in SD-05.

### `GET /api/replay/{id}/next`
1. Find the session. It must be running.
2. Read the first measurement after the position, and the six before it.
3. If there is none, set the status to `finished` and return `{"finished": true}`.
4. Predict the reading, and check the alert rules with the session's threshold.
5. Store the prediction and the new position in one transaction, then return the reading.

If any step fails, nothing is stored and the position stays the same, so the same reading can be requested again. If two requests arrive together, only one moves the position. The other receives `409`, so no reading is repeated.

### `PATCH /api/replay/{id}`
Returns `{"session_id": 1, "status": "paused"}`.

| Current status | `running` | `paused` | `finished` |
|---|---|---|---|
| **running** | No change | Pause | Stop |
| **paused** | Resume from the same position | No change | Stop |
| **finished** | `409` | `409` | No change |

### Errors
| Case | Response |
|---|---|
| Invalid start time, speed, threshold or status | `422` with the reason |
| Unknown session | `404` |
| Next reading requested while paused or finished | `409` |
| Changing a finished session | `409` |
| No trained model, when starting or requesting a reading | `503` |
| No data has been loaded | `503` |

## Use of other modules
| Function | Owner | Use in replay |
|---|---|---|
| `get_model_version()` | Mohammad Harbieh | Check that a model is available before a session starts |
| `predict_next_step_batch(frame)` | Mohammad Harbieh | Predict one reading from a frame of seven |
| `save_predictions(session, predictions, "replay")` | Mohammad Harbieh | Store the prediction. The replay service commits it with the new position. |
| `evaluate(actual_wh, predicted_wh, threshold_wh)` | Amin Himo | Fill `alert` in the response |

In v0.9.0 the alert is also saved to the `alerts` table. It should be saved in the same transaction, so one reading creates one alert.

## Files
| File | Purpose |
|---|---|
| `src/backend/app/api/replay.py` | The three replay requests |
| `src/backend/app/services/replay_service.py` | Session, position, prediction and alert check |
| `src/backend/app/models.py` | `ReplaySession`, as in the ERD |
| `src/backend/app/schemas.py` | Request and response formats |
| `src/backend/app/main.py` | Register the replay requests |

## Test plan
File: `tests/integration/test_replay_api.py`

| Test | Expected result | Requirement |
|---|---|---|
| Start a replay and request three readings | The three readings after the start time, in order | FR-12 |
| Leave out the speed and threshold | 60 and 400 are used | FR-12 |
| Pause, request a reading, then resume | `409` while paused, then the next reading with none missing or repeated | FR-12 |
| Stop, then request a reading or resume | `409` | FR-12 |
| Reach the end of the data | The last reading, then `{"finished": true}` | FR-12 |
| Request a reading | The prediction equals the prediction service's result, and one `replay` prediction is stored | FR-08, FR-13 |
| Actual value above, equal to and below the threshold | An alert only when it is above | FR-13, FR-14 |
| Storing the prediction fails | The position does not change | NFR-03 |
| Two requests for the same position | One reading and one `409` | FR-12 |
| Start too early, start at the end, invalid speed, threshold or status | `422` | NFR-03 |
| Unknown session, no model, no data | `404`, `503`, `503` | NFR-03 |

The whole flow on the Replay page is checked in the end-to-end tests.

## Done when
- Replay returns readings with start, pause, resume and stop.
- Every reading has a next-step prediction, and it is stored.
- All the tests above pass, and all earlier tests still pass.
