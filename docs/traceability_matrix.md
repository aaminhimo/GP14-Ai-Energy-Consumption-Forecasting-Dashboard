
# Traceability Matrix

> Updated at every tag. Status values: *Designed* → *Implemented* → *Passing* (or *Failing* with a note).

| Requirement ID | Use Case / Design Element | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|
| FR-01 | UC-01; SD-01; ERD `measurements` | v0.2.0 | `src/backend/ingest/download.py`, `src/backend/ingest/loader.py` | `tests/unit/test_loader_validation.py`, `tests/integration/test_ingest.py` | Passing (local tests) |
| FR-02 | UC-03; SD-02 | v0.3.0 | `src/backend/app/api/measurements.py`, `services/measurement_service.py` | `tests/integration/test_measurements_api.py` | Passing (local tests) |
| FR-03 | UC-03; SD-02; [history design](history_dashboard_design.md) | v0.4.0 | `src/frontend/history.html`, `src/frontend/history.js` | `tests/system/test_history_page.py` | Passing |
| FR-04 | UC-03; SD-02; [history design](history_dashboard_design.md) | v0.4.0 | `services/measurement_service.py` (summary), `src/frontend/history.html`, `src/frontend/history.js` | `tests/unit/test_summary_stats.py`, `tests/system/test_history_page.py` | Passing |
| FR-05 | UC-02; SD-01 | v0.5.0 | `src/ml/features.py`, `src/ml/training.py` | `tests/unit/test_features.py`, `tests/unit/test_training.py` | Passing (local tests) |
| FR-06 | UC-02; SD-01; ERD `model_runs` | v0.5.0 | `src/ml/train.py`, `src/ml/training.py`, `src/ml/run_records.py` | `tests/unit/test_training.py`, `tests/unit/test_robust_candidates.py`, `tests/integration/test_training_pipeline.py` | Passing (local tests) |
| FR-07 | UC-05; SD-03; [prediction API design](prediction_api_design.md) | v0.6.0 | `src/ml/model_store.py`, `src/backend/app/api/predictions.py`, `src/backend/app/services/prediction_service.py`, `src/backend/app/schemas.py` | `tests/unit/test_model_store.py`, `tests/component/test_prediction_service.py`, `tests/integration/test_predict_api.py` | Passing (local tests; real what-if HTTP 200) |
| FR-08 | UC-05; SD-03; ERD `predictions`; [prediction API design](prediction_api_design.md) | v0.6.0 | `src/backend/app/models.py`, `src/ml/run_records.py` (reused), `src/backend/app/services/prediction_service.py`, `src/backend/app/api/predictions.py` | `tests/component/test_prediction_service.py`, `tests/integration/test_predict_api.py` | Passing (local tests; actual prediction saved and retrieved; batch storage and rollback verified) |
| FR-09 | UC-04; SD-04; [comparison design](comparison_design.md) | v0.7.0 | `src/backend/app/api/compare.py`, `services/comparison_service.py`, `src/frontend/compare.html`, `src/frontend/compare.js` | `tests/integration/test_compare_api.py`, `tests/system/test_compare_page.py` | Passing |
| FR-10 | UC-04; SD-04; [comparison design](comparison_design.md) | v0.7.0 | `services/comparison_service.py`, `src/ml/training.py` (`scores`) | `tests/unit/test_metrics.py`, `tests/integration/test_compare_api.py`, `tests/system/test_compare_page.py` | Passing |
| FR-11 | UC-05; SD-03; [what-if and replay design](whatif_replay_design.md) | v0.8.0 | `src/frontend/whatif.html`, `src/frontend/whatif.js` | `tests/system/test_whatif_page.py` | Passing |
| FR-12 | UC-06; SD-05; ERD `replay_sessions`; [replay backend design](replay_backend_design.md) | v0.8.0 | `src/backend/app/api/replay.py`, `services/replay_service.py`, `src/frontend/replay.html`, `src/frontend/replay.js` | `tests/integration/test_replay_api.py`, `tests/system/test_replay_page.py` | Passing |
| FR-13 | UC-06; SD-05; [replay backend design](replay_backend_design.md) | v0.8.0 | `services/replay_service.py`, `services/prediction_service.py`, `src/frontend/replay.js` | `tests/integration/test_replay_api.py`, `tests/system/test_replay_page.py` | Passing |
| FR-14 | UC-07; SD-05; ERD `alerts` | v0.9.0 | `services/alert_service.py` | `tests/unit/test_alert_rules.py` | Designed |
| FR-15 | UC-07 | v0.9.0 | `src/backend/app/api/alerts.py` | `tests/integration/test_alerts_api.py` | Designed |
| FR-16 | UC-07 | v0.9.0 | `src/backend/app/api/reports.py`, `services/report_service.py` | `tests/integration/test_reports_api.py` | Designed |
| NFR-03 | SD-03 error paths; [prediction API design](prediction_api_design.md) | v0.6.0 | `src/ml/model_store.py`, `src/backend/app/api/predictions.py`, `src/backend/app/schemas.py`, `src/backend/app/main.py` | `tests/unit/test_model_store.py`, `tests/component/test_prediction_service.py`, `tests/integration/test_predict_api.py` | Passing (local tests; 422/503 paths and history availability verified; 83 total tests passed) |
| NFR-04 | [ML pipeline evaluation](ml_pipeline.md) | v0.5.0 | `src/ml/train.py`, `src/ml/training.py` | `tests/unit/test_training.py`, `tests/unit/test_robust_candidates.py`, `tests/integration/test_training_pipeline.py`, generated `models/metrics.json` | Passing (repeated local evaluation; both MAE baselines beaten; environmental sensitivity verified; 36 tests passed) |
