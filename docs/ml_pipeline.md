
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

Model selection is based on validation MAE.

The initial training run failed the baseline acceptance checks. Additional regression candidates were introduced and selected using validation results. The test dataset was subsequently evaluated again, so the final assessment is not a completely independent first-time test.

## 5. Models and baselines

### Initial model candidates

- Linear Regression
- Random Forest
- Gradient Boosting

### Additional model candidates

- Median-based histogram gradient boosting.
- Median-based regression with selected feature subsets.
- Persistence-blended regression for next-step predictions.

### Baselines

- What-if: mean appliance consumption calculated from training data.
- Next-step: persistence using the previous appliance consumption reading.

### Evaluation metrics

- MAE: Mean Absolute Error in Wh.
- RMSE: Root Mean Squared Error in Wh.
- R2: Coefficient of determination.

The acceptance criterion is a lower test MAE than the corresponding baseline.

## 6. Training results

Training date: 2026-12-25.

Source records: 19,735.

Model version: `v0.5.0-20261225T141313-902241a8`.

### Initial training results

| Mode | Model MAE (Wh) | Baseline MAE (Wh) | Result |
|---|---:|---:|---|
| What-if | 89.224 | 52.829 | Failed |
| Next-step | 28.822 | 26.738 | Failed |

### Improved training results

| Metric | What-if | Next-step |
|---|---:|---:|
| Selected model | median_boost_time | median_boost_all |
| Validation MAE | 36.455 | 22.859 |
| Test MAE | 37.508 | 23.040 |
| Test RMSE | 91.250 | 59.921 |
| Test R2 | -0.008 | 0.565 |
| Baseline test MAE | 52.829 | 26.738 |
| MAE improvement | 29.0% | 13.8% |
| Acceptance | Passed | Passed |

Both models satisfy the MAE acceptance criterion.

### Limitations

The selected what-if model uses time features only. Consequently, changing environmental sensor values alone will not change its predictions. Its suitability for interactive environmental what-if scenarios requires further evaluation.

The what-if model also has a slightly negative test R2, indicating limited performance in explaining variations in energy consumption.

The next-step model achieves better MAE, RMSE and R2 than its persistence baseline.

## 7. MLflow experiment tracking

MLflow records training experiments, model parameters and evaluation metrics.

Experiment name: `gp14-energy-training`.

The local tracking database is `mlflow.db`.

Launch the MLflow interface using:

    mlflow ui --backend-store-uri sqlite:///mlflow.db

Open `http://127.0.0.1:5000` in a browser.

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

Verification results: 34 tests passed, with zero failures and one dependency deprecation warning.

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
