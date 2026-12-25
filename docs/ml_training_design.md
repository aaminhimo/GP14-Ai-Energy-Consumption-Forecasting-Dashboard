# v0.5.0 — Model training design

**Owner:** Mohammad Harbieh (20230440)  
**Requirements:** FR-05, FR-06. See [ML pipeline](ml_pipeline.md) and [feature design](features_design.md).

## Data and modes

The UCI Appliances Energy Prediction dataset (ID 374, CC BY 4.0) contains 19,735 ten-minute readings. Wadi's ingestion job drops rv1/rv2 and adds the remaining validated rows to SQLite. The target is appliances_wh in Wh. Training calls the existing load_measurements and build_features functions in src/ml/features.py rather than preparing a different set of inputs.

| Mode | Features | Baseline |
|---|---|---|
| what_if | 25 conditions and 5 time features (30) | Training target mean |
| next_step | Same 30 features plus lag_1, lag_2, lag_3 and rolling_mean_6 (34) | Last observed appliance energy (lag_1) |

The default next-step configuration preserves Wadi's current same-interval sensor conditions, as Harbieh requested. All appliance lag features use previous observations only. This is a conditional next-step prediction when current interval conditions are known; it must not be described as a strict forecast with unknown future conditions. An optional previous-interval setting shifts only the sensor/weather/lights conditions one step back, with the target timestamp and appliance lags unchanged. If the group adopts that option, retrain both models and use that timing consistently in the API and replay. Do not compare the two configurations on the test set to tune/select one.

## Chronological split and model selection

- Sort once by timestamp; no random shuffle.
- First 70% of original readings for training, through the 85% boundary for validation, remaining readings for final testing. On the full dataset these counts are 13,814 / 2,960 / 2,961 for what-if. Next-step omits the first six rows only from training (13,808 / 2,960 / 2,961) so both modes have the same evaluation dates.
- Fit the three candidate models on the training data only: linear regression (StandardScaler in a Pipeline), random forest, gradient boosting. Set random seed 42 for tree models; keep nonnegative Wh predictions.
- Select the candidate with the lowest validation MAE for each mode. Evaluate the selected model and corresponding baseline on the test set, without adjusting the model based on test scores. Report actual MAE and RMSE in Wh and R² (unitless).
- Acceptance: each selected model must have strictly lower test MAE than its baseline. If it does not, report failure, do not tag the version and agree on a corrective plan that avoids test-set tuning.

## Interfaces, artifacts and experiment tracking

- Entry point: python -m src.ml.train
- Uses make_engine() from the existing database layer.
- models/energy_model.joblib contains a dict with keys version, models (mode -> fitted pipeline), feature_names (mode -> ordered list), model_run_versions (mode -> unique database version), next_step_conditions, target.
- models/metrics.json contains actual validation and test scores, chronological boundaries, counts, and baseline acceptance checks. Each run also retains a version-specific copy under models/runs/<version>/.
- model_runs follows the existing ERD. Because a bundled artifact contains two independent models, one row per mode records the algorithm and metrics; both rows refer to the same version-specific artifact and are distinguished by a version suffix. This is a refinement to discuss with teammates implementing prediction storage.
- MLflow uses a local SQLite tracking store (mlflow.db) and local artifact folder (mlartifacts/), experiment gp14-energy-training. Candidate runs track training parameters, validation metrics and model artifacts. Baselines and selected-model runs track test metrics separately. Neither comparison nor replay needs the MLflow server; the prediction API loads the joblib bundle from a trusted project-generated location.
- The editable training class view is in uml/class/class_training.mmd; a rendered image is in uml/rendered/class_training.svg.

## Verification and records

1. Existing tests must pass before adding training.
2. Check chronological split boundaries, aligned warmup rows, mean/persistence baselines, test-independent selection and nonnegative outputs.
3. Check both modes on a small synthetic SQLite database, including a loadable joblib bundle and both model-run records.
4. Run on the full ingested dataset and confirm both baseline criteria and MLflow experiment runs.
5. Record measured results in docs/ml_pipeline.md, update the shared AI log and traceability matrix; reviewer records what they actually checked. Do not mark the full version complete until all acceptance checks pass.
