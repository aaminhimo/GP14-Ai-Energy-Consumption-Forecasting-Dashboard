# ML Pipeline

> Version: v0.5.0 | Owner: Mohammad Harbieh | Evidence: [dataset/dataset_analysis.md](dataset/dataset_analysis.md)

The ML model is a component of the software system, consisting of the ML Training Pipeline and the Model Artifact Store.

## 1. Dataset source and licence

- Dataset: UCI Appliances Energy Prediction (ID 374).
- Licence: CC BY 4.0.
- Accessed: 2026-11-11.
- Original dataset: 19,735 rows and 29 columns.
- Source: measurement records stored in the project database.

## 2. Target variable

The target variable is `appliances_wh`, representing the energy consumed by household appliances during a 10-minute interval, measured in watt-hours (Wh).

## 3. Preprocessing pipeline

1. Parse timestamps and sort measurements chronologically.
2. Validate measurements during data ingestion.
3. Exclude the random variables `rv1` and `rv2`.
4. Generate hour, weekday, weekend and cyclic time features.
5. For next-step prediction, generate three lag features and a six-step rolling mean using previous measurements.
6. Remove the initial six rows when lag history is unavailable.
7. Apply model-specific preprocessing within scikit-learn pipelines fitted on training data.

Feature engineering is provided by `src/ml/features.py`.

The next-step model uses current-interval sensor conditions and previous appliance readings. Its predictions are therefore conditional on known sensor conditions.

## 4. Train, validation and test strategy

The dataset is split chronologically without shuffling.

| Split | Share | Start | End |
|---|---|---|---|
| Training | 70% | 2016-01-11 17:00 | 2016-04-16 15:10 |
| Validation | 15% | 2016-04-16 15:20 | 2016-05-07 04:30 |
| Testing | 15% | 2016-05-07 04:40 | 2016-05-27 18:00 |

| Mode | Training | Validation | Testing |
|---|---:|---:|---:|
| What-if | 13814 | 2960 | 2961 |
| Next-step | 13808 | 2960 | 2961 |

Model selection is based on validation MAE among candidates eligible for the mode. All what-if candidates must retain the environmental conditions so that the model can support interactive scenarios.

The initial training run failed the baseline acceptance checks. Additional regression candidates were introduced and selected using validation results. The second run passed both MAE checks, but a teammate review found that the selected time-only what-if model did not respond to environmental changes. The restricted what-if candidates were removed for functional reasons, and the remaining candidates were compared using validation MAE before the third full evaluation. All three full evaluations reused the same chronological test set, so the final assessment is not a completely independent first-time test.

## 5. Models and baselines

### Initial model candidates

- Linear Regression
- Random Forest
- Gradient Boosting

### Additional model candidates

- Median-based histogram gradient boosting with all features, eligible in both modes.
- Median-based regression with selected feature subsets, eligible in next-step mode only.
- Persistence-blended regression for next-step predictions.

The earlier time-only and time-and-lights what-if candidates are no longer eligible.

### Baselines

- What-if: mean appliance consumption calculated from training data.
- Next-step: persistence using the previous appliance consumption reading.

### Evaluation metrics

- MAE: Mean Absolute Error in Wh.
- RMSE: Root Mean Squared Error in Wh.
- R2: Coefficient of determination.

The acceptance criterion is a lower test MAE than the corresponding baseline.

## 6. Training results and review correction

Latest training date: 2026-12-26.

Source records: 19,735.

Model version: `v0.5.0-20261226T131945-002ee5a5`.

### Initial training results (2026-12-25)

| Mode | Model MAE (Wh) | Baseline MAE (Wh) | Result |
|---|---:|---:|---|
| What-if | 89.224 | 52.829 | Failed |
| Next-step | 28.822 | 26.738 | Failed |

### First improvement (2026-12-25)

Run `v0.5.0-20261225T141313-902241a8` selected `median_boost_time` for what-if (test MAE 37.508 Wh) and `median_boost_all` for next-step (test MAE 23.040 Wh). Both beat their MAE baselines. Kareem independently reproduced the 34 passing tests and evaluation scores but found that the time-only model ignored changes in temperature, humidity and lighting, preventing interactive what-if scenarios from working correctly.

### Corrected training results (2026-12-26)

The restricted what-if candidates were removed. Full-input `median_boost_all` was selected using validation MAE in both modes. The next-step model and its configuration are unchanged.

| Metric | What-if | Next-step |
|---|---:|---:|
| Selected model | median_boost_all | median_boost_all |
| Validation MAE (Wh) | 36.665 | 22.859 |
| Test MAE (Wh) | 50.322 | 23.040 |
| Test RMSE (Wh) | 86.293 | 59.921 |
| Test R2 | 0.098 | 0.565 |
| Baseline test MAE (Wh) | 52.829 | 26.738 |
| Baseline test RMSE (Wh) | 90.892 | 66.837 |
| Baseline test R2 | -0.0004 | 0.459 |
| MAE improvement vs baseline | 4.7% | 13.8% |
| Acceptance | Passed | Passed |

Both selected models satisfy the MAE acceptance criterion. The corrected what-if model has a higher MAE than the previous time-only model, but retains environmental inputs and still beats its mean baseline.

### Environmental sensitivity verification

The latest saved what-if model was checked on the 2,960 validation rows. For each input independently, the prediction at the input's 10th validation percentile was compared with the prediction at its 90th validation percentile, with time and all other inputs held fixed. A difference greater than 0.000001 Wh was counted as a changed prediction.

| Input | Changed predictions | Share |
|---|---:|---:|
| Temperature (t1) | 2696 / 2960 | 91.1% |
| Humidity (rh_1) | 2644 / 2960 | 89.3% |
| Lighting (lights_wh) | 2639 / 2960 | 89.2% |

Two additional regression tests check the permitted what-if candidates and environmental sensitivity on controlled synthetic data.

### Limitations

The model accepts all environmental inputs and responds to representative changes, but not every input change necessarily alters a prediction. Sensitivity does not establish a causal relationship. The what-if model's positive but modest test R2 of 0.098 indicates limited explanatory power; results are based on one historical dataset and a repeatedly evaluated test partition. The next-step model is a conditional prediction using current-interval conditions, not an unconditional forecast of unknown future sensor readings. Prediction API and interactive screen integration remain future increments.

## 7. MLflow experiment tracking

MLflow records training experiments, model parameters and evaluation metrics.

Experiment name: `gp14-energy-training`.

The local tracking database is `mlflow.db`.

Launch the MLflow interface using:

    mlflow ui --backend-store-uri sqlite:///mlflow.db --workers 1

Open `http://127.0.0.1:5000` in a browser. In MLflow 3.19.0, select Model training rather than GenAI and open the experiment. The version tag distinguishes the latest corrected evaluation from the earlier runs.

![MLflow runs](images/mlflow_runs.png)

## 8. Model artifacts and database storage

The training pipeline generates:

- `models/energy_model.joblib`: Trained models, feature names and model version information.
- `models/metrics.json`: Evaluation metrics and acceptance results.
- Versioned training artifacts under `models/runs/`.
- Model run records in the `model_runs` database table.

Generated model artifacts and local MLflow files are excluded from Git tracking.

## 9. Running the training pipeline

Install project dependencies:

    python -m pip install -r requirements.txt

Load measurements into the database:

    python -m src.backend.ingest.loader

Evaluate candidates using validation data only:

    python -m src.ml.train --validation-only

Run full model training:

    python -m src.ml.train

Run project tests:

    python -m pytest

Verification results after the review correction: 36 tests passed, with zero failures and one existing dependency deprecation warning (including two new regression tests).

Developer verification is complete. Kareem Qasmiya reviewed the corrected version and approved pull requests #28, #29 and #30.

## 10. Prediction service integration (v0.6.0)

The next development increment will integrate the trained models with the backend prediction service.

Planned functionality:

- Load trained model artifacts at application startup.
- Expose what-if predictions through POST /api/predict.
- Support comparison and replay functionality.
- Store predictions with their associated model run information.
- Return HTTP 503 when required model artifacts are unavailable.

## 11. System data flow

    Dataset
      |
    Database
      |
    Feature Engineering
      |
    Model Training and Evaluation
      |
    MLflow and Model Artifact Store
      |
    Prediction API (v0.6.0)
      |
    Dashboard
