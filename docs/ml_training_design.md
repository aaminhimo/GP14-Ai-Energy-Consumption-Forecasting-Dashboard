# v0.5.0 — Model training design

**Owner:** Mohammad Harbieh (20230440)  
**Requirements:** FR-05, FR-06. See [ML pipeline](ml_pipeline.md) and [feature design](features_design.md).

## Data and modes

The UCI Appliances Energy Prediction dataset (ID 374, CC BY 4.0) contains 19,735 ten-minute readings. Wadi's ingestion job drops rv1/rv2 and adds the remaining validated rows to SQLite. The target is appliances_wh in Wh. Training calls the existing load_measurements and build_features functions in src/ml/features.py rather than preparing a different set of inputs.

| Mode | Features | Baseline |
|---|---|---|
| what_if | 25 conditions and 5 time features (30) | Training target mean |
| next_step | Same 30 features plus lag_1, lag_2, lag_3 and rolling_mean_6 (34) | Last observed appliance energy (lag_1) |

The default next-step configuration uses current-interval sensor conditions, consistent with the existing feature contract. All appliance lag features use previous observations only. This is a conditional next-step prediction when current interval conditions are known; it must not be described as a strict forecast with unknown future conditions. An optional previous-interval setting shifts only the sensor/weather/lights conditions one step back, with the target timestamp and appliance lags unchanged. If the group adopts that option, retrain both models and use that timing consistently in the API and replay. Do not compare the two configurations on the test set to tune/select one.

## Chronological split and model selection

- Sort once by timestamp; no random shuffle.
- First 70% of original readings for training, through the 85% boundary for validation, remaining readings for final testing. On the full dataset these counts are 13,814 / 2,960 / 2,961 for what-if. Next-step omits the first six rows only from training (13,808 / 2,960 / 2,961) so both modes have the same evaluation dates.
- Fit the candidate models on the training data only. The original candidates remain: linear regression (StandardScaler in a Pipeline), random forest and gradient boosting. The revised candidate set also contains full-input median regression and next-step feature-subset strategies, described below. All eligible what-if candidates retain all environmental conditions. Set random seed 42 for tree models and clip reported predictions to nonnegative Wh.
- Select the candidate with the lowest validation MAE for each mode. Evaluate the selected model and corresponding baseline on the test set. Report actual MAE and RMSE in Wh and R² (unitless). The initial full evaluation failed the MAE acceptance checks. New candidates were compared on validation data only, followed by a repeat full evaluation. The subsequent review identified a functional issue with the time-only what-if model, so the two restricted what-if candidates were removed. The corrected candidates were again compared on validation data before a third full test evaluation. Because the same test set was evaluated repeatedly, the reported results are not an independent first-time test.
- Acceptance: each selected model must have strictly lower test MAE than its baseline. If it does not, report failure, do not tag the version and agree on a corrective plan that avoids test-set tuning.

## Revised regression candidates

Appliance energy readings have spikes. The additional candidates use shallow histogram gradient boosting with absolute-error loss rather than optimizing squared error. This aligns candidate fitting with the MAE acceptance criterion. The candidate configuration uses a random seed of 42, 120 iterations, 15 maximum leaf nodes, a minimum of 30 samples per leaf, a learning rate of 0.06 and L2 regularization of 2.0.

| Mode | Additional candidates |
|---|---|
| what_if | median_boost_all |
| next_step | median_boost_all, median_boost_lags, median_boost_lags_time_lights, persistence_blend_25, persistence_blend_50 |

The feature-subset candidates are now limited to next-step mode and use a ColumnTransformer inside their Pipeline. The input contract remains the full feature list even for a next-step candidate that uses only a subset. The time-only and time-and-lights what-if candidates were removed following Kareem's review because they discarded environmental conditions. The PersistenceBlendRegressor fits a learned model and combines its predictions with lag_1: (1 - weight) * lag_1 + weight * learned_prediction. The tested learned-model weights are 0.25 and 0.50.

TrainingMethods represents the functions in src/ml/training.py, and TrainingEntry represents src/ml/train.py. The new validation_only entry point calls validate_mode and fit_candidates without evaluating test metrics, saving new model files or recording MLflow runs. The full training path calls train_mode and saves results and artifacts.

## Evaluation outcome and limitations

| Mode | Selected candidate | Validation MAE (Wh) | Test MAE (Wh) | Baseline test MAE (Wh) |
|---|---|---:|---:|---:|
| what_if | median_boost_all | 36.665 | 50.322 | 52.829 |
| next_step | median_boost_all | 22.859 | 23.040 | 26.738 |

Both modes pass the test MAE acceptance criterion for the recorded run v0.5.0-20261226T131945-002ee5a5. See [ML pipeline](ml_pipeline.md) for the initial results, full metrics and evaluation limitations.

Kareem independently reproduced the earlier 34 passing tests and evaluation scores, but found that the previous selected what-if model used only time features. Although that model had a lower test MAE of 37.508 Wh, it was unsuitable for interactive environmental scenarios. The corrected what-if model receives all 30 features and achieves a positive test R2 of 0.098. The next-step model retains all 34 features and the current-interval timing contract.

The actual trained what-if artifact was checked on 2,960 validation rows by varying one input from its 10th to 90th validation percentile while keeping time and all other inputs fixed. Predictions changed on 2,696 rows for t1, 2,644 rows for rh_1 and 2,639 rows for lights_wh. These checks demonstrate sensitivity to representative inputs, not a guaranteed response to every change or a causal effect. The reuse of the test set and the modest what-if R2 remain limitations. Kareem Qasmiya reviewed the correction and approved it in pull requests #28, #29 and #30.

## Interfaces, artifacts and experiment tracking

- Entry point: `python -m src.ml.train`. Validation-only command: `python -m src.ml.train --validation-only`.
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
4. Check regression candidate feature selection, persistence blending and validation-only operation. Run on the full ingested dataset and confirm both baseline criteria. Inspect the recorded MLflow experiment runs. Two regression tests now check that restricted what-if candidates are excluded and that full-input median boosting responds to controlled synthetic changes in temperature, humidity and lighting. The revised local test suite reported 36 passed and one existing dependency warning. The actual trained artifact was also verified for environmental sensitivity as described above.
5. Record measured results in docs/ml_pipeline.md, update the shared AI log and traceability matrix; reviewer records what they actually checked. Do not mark the full version complete until all acceptance checks pass.
