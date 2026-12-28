# v0.7.0 Comparison design

Owner: Kareem Qasmiya. Requirements: FR-09, FR-10, NFR-01, NFR-03. Related: UC-04, SD-04.
Uses: [ML pipeline](ml_pipeline.md), [history page design](history_dashboard_design.md), prediction service (v0.6.0).

**Question this version answers:** how close are the predictions to the actual values?

## Scope
In this version: `GET /api/compare` and the Comparison page.
Not in this version: the prediction service and the stored predictions table (v0.6.0), what-if and replay (v0.8.0).

## Requirement specifications

### FR-09 Actual and predicted energy chart
| Field | Specification |
|---|---|
| **Function** | Show actual and predicted appliance energy for a chosen period |
| **Description** | Draws both series on one time chart, so the differences are visible |
| **Inputs** | Start date, end date |
| **Source** | Energy Analyst (dates); measurements and stored predictions |
| **Outputs** | Line chart of actual and predicted energy, in Wh per 10 minutes |
| **Destination** | Comparison page |
| **Action** | Read the measurements, reuse the stored predictions, predict and store the missing ones, then draw both series |
| **Requires** | Prediction service (v0.6.0), `GET /api/compare` |
| **Precondition** | The dataset has been loaded (UC-01) and a trained model is available (UC-02) |
| **Postcondition** | The chart shows the chosen period |
| **Side effects** | New predictions are stored with the source `compare` |

### FR-10 Error values
| Field | Specification |
|---|---|
| **Function** | Calculate MAE, RMSE and R² for the chosen period |
| **Description** | Measures how far the predictions are from the actual values |
| **Inputs** | Actual and predicted energy for every reading in the period |
| **Source** | Measurements and stored predictions |
| **Outputs** | MAE (Wh), RMSE (Wh), R² (no unit) |
| **Destination** | Comparison page |
| **Action** | Calculate the three values as defined below, before the chart is downsampled |
| **Requires** | At least one reading that has a prediction |
| **Precondition** | Every compared reading has an actual and a predicted value |
| **Postcondition** | The values describe the same period as the chart |
| **Side effects** | None |

## Activity diagram

![Compare actual and predicted energy](../uml/rendered/activity_compare.svg)

Editable source: [`uml/activity/activity_compare.drawio`](../uml/activity/activity_compare.drawio)

## Metric definitions
*y* is the actual value, *p* the predicted value, *m* the mean of the actual values, and *n* the number of compared readings.

| Metric | Formula | Meaning | Better when |
|---|---|---|---|
| MAE | Σ \|y − p\| / n | Average size of the error, in Wh | Lower |
| RMSE | √( Σ (y − p)² / n ) | Like MAE, but large errors count more, in Wh | Lower |
| R² | 1 − Σ (y − p)² / Σ (y − m)² | Share of the variation the model explains. 1 is perfect, 0 is no better than always predicting the mean, and it can be negative. | Closer to 1 |

- They are calculated by `scores` in `src/ml/training.py`, the function already used to evaluate the model, so both parts of the system use the same definitions.
- R² is `null` when fewer than two readings are compared, or when all the actual values are equal, because the formula would divide by zero.

## Which prediction is compared
The **next-step** model: it predicts each reading from its conditions and the readings before it.

| Reason | Detail |
|---|---|
| The input exists | For historical data, the earlier readings are known |
| It is more accurate | Test MAE is 23.040 Wh and R² is 0.565 ([ML pipeline](ml_pipeline.md)) |
| It matches replay | Replay (FR-13) also uses next-step predictions |

The model needs the six readings before each prediction:
- The six readings before the start date are read as well, but they are not shown.
- The first six readings of the dataset have no prediction, so they are left out of the comparison.

**Training data.** The model learned from readings before 2016-05-07 04:40, so its errors there are not a fair test. The page opens on a period after that date, and shows a note when the chosen period starts before it. The date is read from `chronological_periods.test` in `models/metrics.json`. If that file is missing or belongs to another model version, `includes_training_data` is `null` and the page says that it is not known.

## API
`GET /api/compare?start=2016-05-21T00:00:00&end=2016-05-27T23:50:00`

```json
{"count": 973,
 "downsampled": false,
 "model_version": "v0.5.0-...",
 "includes_training_data": false,
 "metrics": {"mae": 29.9, "rmse": 74.2, "r2": 0.58},
 "points": [{"timestamp": "2016-05-21T00:00:00", "actual_wh": 50, "predicted_wh": 52.4}]}
```

`count` is the number of compared readings. Above 5,000 points the chart is downsampled in the same way as the measurements API; the metrics still use every reading.

| Case | Response |
|---|---|
| Date missing or invalid, start not before end, or period outside the data | `422` with the reason |
| No reading in the period can be compared | `200` with `count` 0, no points, and `null` metrics |
| No data has been loaded | `503` |
| No trained model is available | `503` |
| The predictions cannot be read or stored | `503` |

Stored predictions are reused only when they have the source `compare` and come from the current model version. After retraining, new predictions are made.

## Page layout
The page uses the shared navigation bar, style and controls of the History page.

| Area | Content |
|---|---|
| Controls | Start date, end date and a **Show** button. Opens on 2016-05-21 to 2016-05-27. |
| Message line | Loading, errors, downsampling and the training data note |
| Chart | Actual and predicted energy on one chart, with a title, units, a legend and values on hover |
| Error table | MAE, RMSE and R², each with its unit and a short explanation |
| Model | The model version used |

The date checks, the messages and clearing the old results after a failure work as on the History page. When R² is `null`, the table shows "Not available".

## Use of the prediction service (v0.6.0)
Functions from `prediction_service.py`, as written in Mohammad Harbieh's design (`docs/prediction_api_design.md`):

| Function | Use in the comparison |
|---|---|
| `get_model_version()` | Fill `model_version`. Its `ModelUnavailableError` becomes `503`. |
| `predict_next_step_batch(frame)` | Predict the period in one call. The frame starts six readings earlier and has no gaps. |
| `save_predictions(session, predictions, source)` | Store only the missing predictions, with the source `compare`. The comparison service commits them together. |

Stored predictions are matched by the next-step model run in `model_runs`, because each prediction points to that record.

## Files
| File | Purpose |
|---|---|
| `src/backend/app/api/compare.py` | The `/api/compare` endpoint |
| `src/backend/app/services/comparison_service.py` | Match actual and predicted values, and calculate the metrics |
| `src/frontend/compare.html`, `compare.js` | Comparison page |
| `src/frontend/nav.js` | Mark the page as available |
| `src/backend/app/main.py` | Register the endpoint |

## Test plan
| Test | File | Expected result | Requirement |
|---|---|---|---|
| Metrics for a small example worked out by hand | `tests/unit/test_metrics.py` | Same MAE, RMSE and R² | FR-10 |
| All actual values equal, or one reading | `tests/unit/test_metrics.py` | R² is `null` | FR-10 |
| Metrics for the whole test period | Checked with the full dataset | Same as the next-step test results in `models/metrics.json` | FR-10 |
| Same request sent twice | `tests/integration/test_compare_api.py` | Same answer, and no duplicate predictions stored | FR-08, FR-09 |
| New model version | `tests/integration/test_compare_api.py` | Old stored predictions are not reused | FR-09 |
| Period that includes the first six readings of the dataset | `tests/integration/test_compare_api.py` | Those readings are left out | FR-09 |
| Invalid period, no data, no model | `tests/integration/test_compare_api.py` | `422`, `503`, `503` | NFR-03 |
| ST-09 Open the page and choose a period | `tests/system/test_compare_page.py` | One chart with two series inside the period | FR-09 |
| ST-10 Compare the error table with the API | `tests/system/test_compare_page.py` | Same values after rounding | FR-10 |
| ST-11 Period that includes training data | `tests/system/test_compare_page.py` | The note is shown | FR-10 |
| ST-12 Invalid dates, or the API fails | `tests/system/test_compare_page.py` | A clear message is shown, and the old results are cleared | NFR-03 |

## Done when
- The chart overlays actual and predicted values for a chosen period.
- MAE, RMSE and R² match an offline calculation.
- All the tests above pass, and all earlier tests still pass.
