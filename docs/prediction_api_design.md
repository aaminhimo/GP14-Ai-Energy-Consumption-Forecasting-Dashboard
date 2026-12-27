# v0.6.0 — Prediction API and storage design

**Owner:** Mohammad Harbieh (20230440)  
**Requirements:** FR-07, FR-08, NFR-03; supports FR-09, FR-10, FR-12 and FR-13.  
**Related design:** UC-05, SD-03, [ML pipeline](ml_pipeline.md), [what-if and replay design](whatif_replay_design.md), [API contract](api_contract.md), [ERD](../uml/data/erd.mmd).

## 1. Scope and dependencies

- Reuse the trained v0.5.0 joblib bundle and the existing feature engineering, database configuration and model-run records. No new training algorithm or dataset change is required.
- Implement the what-if API, model loading, prediction persistence and retrieval. Expose reusable batch prediction and persistence functions for the comparison and replay owners.
- Comparison endpoints, replay sessions, alert handling and frontend pages remain the responsibility of their respective owners.
- The artifact and the matching model-run records must be generated locally using the existing training pipeline. Never commit the dataset, generated model, MLflow database or local application database.

## 2. Model loading and prediction

The proposed `src/ml/model_store.py` loads `models/energy_model.joblib` once during FastAPI startup from the trusted project artifact location. It verifies the artifact contains the two fitted models, their ordered feature names, the bundle version, per-mode model-run versions, the target `appliances_wh` and the next-step condition timing. It performs inference only; it does not fit models or require an MLflow server.

If the artifact is absent, unreadable or incompatible, mark the store unavailable and log the reason. Prediction operations raise a dedicated `ModelUnavailableError`; the HTTP layer returns 503. The historical measurement routes continue to work. `GET /api/health` reports the actual model-loaded state.

Reuse `feature_names`, `build_features` and `predict_wh` to preserve the training feature order and nonnegative Wh predictions. Reject missing or nonfinite inputs, and do not expose current appliance energy as a next-step feature. Model predictions must be finite. The current bundle uses same-interval conditions for next-step prediction; the optional previous-interval configuration must respect the saved timing. This is a conditional prediction rather than a strict forecast with unknown future conditions.

## 3. HTTP interface

Proposed what-if contract follows the existing team design. The implementation will use HTTP 200 on success.

### POST /api/predict

Request example (all 25 condition fields are required):

```json
{
  "timestamp": "2016-05-01T12:00:00",
  "conditions": {
    "lights_wh": 10,
    "t1": 22, "rh_1": 42,
    "t2": 22, "rh_2": 42,
    "t3": 22, "rh_3": 42,
    "t4": 22, "rh_4": 42,
    "t5": 22, "rh_5": 42,
    "t6": 15, "rh_6": 60,
    "t7": 22, "rh_7": 42,
    "t8": 22, "rh_8": 42,
    "t9": 22, "rh_9": 42,
    "t_out": 15, "press_mm_hg": 760, "rh_out": 60,
    "windspeed": 3, "visibility": 40, "tdewpoint": 7
  }
}
```

Example response (illustrative, not a measured prediction):

```json
{
  "predicted_wh": 75.0,
  "unit": "Wh",
  "model_version": "v0.5.0-example"
}
```

- Use Pydantic request/response schemas; require the complete condition set defined by `CONDITION_COLUMNS`, reject unknown fields, missing values, nonnumeric values and nonfinite numbers. Accept finite integer or decimal sensor values (including decimal lights values from summary means).
- Use a timezone-naive timestamp in the dataset's local clock convention. Derive the five time features on the server; no appliance target or lag inputs are supplied by the what-if form.
- Invalid inputs return HTTP 422 with field errors. Missing/unavailable model or missing matching model-run record returns HTTP 503 with a clear message. Do not return a successful prediction until it is saved.
- The returned model version identifies the bundle used to predict. Each stored prediction references the exact mode-specific model-run row.

### GET /api/predictions

FR-08 also requires retrieval. Proposed read endpoint: `GET /api/predictions?limit=100&offset=0`. Return stored prediction records in descending ID order using bounded pagination (limit 1–1000, offset nonnegative). Each record exposes its ID, measurement ID (nullable), model-run ID, model-run version, source, input features, predicted Wh and creation timestamp. Include the bundle version as well, derived from the per-mode record version. Retrieval does not require a loaded model artifact. An empty store returns an empty list.

A single stored prediction can also be retrieved by `GET /api/predictions/{id}` (404 if not found). Reads must never insert or change records.

## 4. Internal interface for comparison and replay

Proposed functions in `src/backend/app/services/prediction_service.py`:

| Function | Contract |
|---|---|
| `get_model_version()` | Current bundle version; raises `ModelUnavailableError` if no usable bundle is loaded. |
| `predict_what_if(timestamp, conditions)` | Generate one result from 25 conditions and the timestamp. No database write. |
| `predict_next_step_batch(frame)` | Generate results for consecutive 10-minute measurement rows using one batch model call. No database write. |
| `save_predictions(session, predictions, source)` | Persist a batch and flush to assign IDs. Return saved ORM records in result order. The caller owns commit/rollback. |

Prediction results carry `measurement_id`, `timestamp`, `mode`, `predicted_wh`, `input_features`, `model_version` and `model_run_version`. Expose the unavailable-model exception for callers to translate to HTTP 503. The store also exposes the saved next-step conditions timing.

For `predict_next_step_batch`:

1. Supply a pandas DataFrame containing the measurement ID, timestamp, `appliances_wh` and all 25 condition columns. Include six actual consecutive 10-minute readings before the first requested prediction. For replay of one interval, pass six preceding readings plus that interval.
2. Sort and validate timestamps, IDs, completeness, uniqueness and 10-minute continuity. Require at least seven rows. Reject invalid data rather than silently misaligning predictions.
3. Derive four lag/rolling features from previous appliance values only, matching v0.5.0. Reuse the saved feature order and condition timing. Predict all eligible rows together.
4. Return one result per row after the six warmup rows, in timestamp order, preserving its measurement ID and timestamp. The first six rows are context only. A batch of N consecutive rows returns N−6 results; callers should fetch the history before their requested range.

The comparison service can call the batch function once, then store all results with source `compare`. Replay can call it with its seven-row window and persist the result with source `replay`, in the same transaction as its own alert/session updates. The public what-if endpoint calls the same persistence function with source `whatif`. The team should confirm these function names and response shapes before integration.

## 5. Database design and transaction ownership

Add the `Prediction` ORM class to `src/backend/app/models.py`, retaining the existing `Measurement` class and reusing `ModelRun` from `src/ml/run_records.py`. No duplicate model-run table is needed.

| predictions column | Type / constraint |
|---|---|
| id | Integer, primary key |
| measurement_id | Foreign key to measurements.id; null for what-if |
| model_run_id | Required foreign key to model_runs.id |
| source | Required: whatif, compare or replay |
| input_features | JSON, exact ordered-model feature values plus prediction timestamp |
| predicted_wh | Float, finite and nonnegative |
| created_at | Datetime, UTC |

What-if rows have no measurement ID. Compare/replay rows reference their source reading. Look up the appropriate `ModelRun.version` using the result's per-mode version, never just the newest database row. Verify references and source/mode consistency before saving. Do not store the current target as a model input. Inference and persistence are separate so other services can combine their writes transactionally. The API commits the what-if transaction; batch callers commit or roll back their own transactions. Initialize missing ORM tables without deleting existing data. Maintain the existing measurements session dependency and preserve its endpoints.

## 6. Software structure

| Module | Responsibility |
|---|---|
| `src/ml/model_store.py` | Load and validate trained artifact, model metadata and model availability |
| `src/backend/app/models.py` | Prediction ORM; reuse existing ModelRun |
| `src/backend/app/schemas.py` | Validate HTTP request and serialize response / stored records, preserve existing schemas |
| `src/backend/app/services/prediction_service.py` | Feature preparation, single and batch inference, model version, persistence and retrieval |
| `src/backend/app/api/predictions.py` | Prediction and retrieval endpoints, transaction and HTTP error handling |
| `src/backend/app/main.py` | Startup and health status; register prediction router without removing measurements router |

Editable class view: [class_prediction_v0.6.0.mmd](../uml/class/class_prediction_v0.6.0.mmd). Rendered view: [class_prediction_v0.6.0.svg](../uml/rendered/class_prediction_v0.6.0.svg). The original design-phase class diagram is retained as a historical reference.

## 7. Verification and acceptance

| Requirement | Planned verification |
|---|---|
| FR-07 | Valid complete request returns finite nonnegative Wh and bundle version. Changing relevant environmental inputs can change predictions. Feature order and values agree with the trained model. |
| FR-08 | Successful what-if prediction is stored and retrievable with the exact inputs, source and correct model-run link. Batch predictions/IDs are aligned and saved together. Failed transactions do not leave partial committed rows. |
| NFR-03 | Missing and malformed fields, unknown inputs, nonfinite values and invalid timestamp return 422. Missing or incompatible artifact and missing model-run record return 503 for prediction. Historical endpoints stay available. |

Planned automated tests: `tests/unit/test_model_store.py`, `tests/component/test_prediction_service.py`, `tests/integration/test_predict_api.py`. Include warmup, gaps, current/previous conditions, no target leakage, prediction version and batch storage checks. Run the existing test suite, then a local smoke test with the v0.5.0 generated artifact and ingested database. Record actual results and reviewer findings in the shared AI log and traceability matrix after implementation. Do not claim tests passed until executed.

**Status:** design proposal; implementation and review pending.
