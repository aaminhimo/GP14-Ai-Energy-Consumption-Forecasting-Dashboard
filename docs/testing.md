# Testing

Run everything with `python -m pytest`, or one level with, for example, `python -m pytest tests/unit`.

## Levels
| Level | What it checks here | Folder | Tests |
|---|---|---|---|
| Unit | One function: file validation, features, metrics, alert rules, training steps | `tests/unit` | 54 |
| Component | The prediction service with a small model | `tests/component` | 8 |
| Integration | API, services and a real SQLite database together; ingestion and training | `tests/integration` | 113 |
| System | A person's steps on each page, in a real browser with the app running | `tests/system` | 64 |
| **Total** | | | **239** |

pytest counts one test with several inputs once for each input. Model quality (NFR-04) is checked by the training command, which compares both models with their baselines on the test data; see [ml_pipeline.md](ml_pipeline.md).

## Rules
- Tests use the 432-row sample in `data/sample/` or small made-up data, so they do not need the full download.
- Every test uses its own temporary database and model. The real `data/energy.db` is never changed.
- System tests need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
- Every working version ships with passing tests. A failing test is fixed or explained, never deleted.

## Coverage by requirement
| Requirement | Main tests |
|---|---|
| FR-01 | `test_loader_validation.py`, `test_ingest.py` |
| FR-02 to FR-04 | `test_measurements_api.py`, `test_summary_stats.py`, `test_history_page.py` |
| FR-05, FR-06 | `test_features.py`, `test_training.py`, `test_robust_candidates.py`, `test_training_pipeline.py` |
| FR-07, FR-08 | `test_model_store.py`, `test_prediction_service.py`, `test_predict_api.py` |
| FR-09, FR-10 | `test_metrics.py`, `test_compare_api.py`, `test_compare_page.py` |
| FR-11 | `test_whatif_page.py` |
| FR-12, FR-13 | `test_replay_api.py`, `test_replay_page.py` |
| FR-14, FR-15 | `test_alert_rules.py`, `test_alerts_api.py`, `test_alerts_page.py` |
| FR-16 | `test_reports_api.py`, `test_reports_page.py` |
| NFR-01 | Timing test in `test_measurements_api.py` |
| NFR-02 | `test_performance.py` |
| NFR-03 | Error cases in every API and page test |

The full mapping is in the [traceability matrix](traceability_matrix.md).

## Manual check before a release
On a clean copy of `main`, with the full dataset and a trained model:

1. `python -m pytest` passes.
2. **History:** choose a week and see three charts and the summary.
3. **Comparison:** choose a week and see both lines and the error values.
4. **What-if:** press Predict, then change the kitchen temperature and predict again.
5. **Replay:** start 2016-05-21 09:00 at speed 600 with threshold 400. Pause, resume and stop. An alert appears at 09:40 (790 Wh).
6. **Alerts:** the alert from step 5 is in the log.
7. **Reports:** choose 21 to 27 May, then export the CSV file and open it.

## Results
| Date | Version | Computer | Result | Checked by |
|---|---|---|---|---|
| 29 Dec 2026 | v1.0.0 | Windows, Python 3.12, fresh clone | 239 tests passed with 3 warnings; environment check, data load, training and steps 2–7 passed; API documentation opened at `/docs` | Mohammad Wadi |
