# Requirements

> Version: v1.0.0 · IDs are stable: never renumber; mark removed ones as *withdrawn*.

## Use cases

| ID | Use case | Primary actor | Requirements |
|---|---|---|---|
| UC-01 | Ingest dataset | Data Scientist | FR-01 |
| UC-02 | Train and evaluate model | Data Scientist | FR-05, FR-06 |
| UC-03 | View historical measurements | Energy Analyst | FR-02, FR-03, FR-04 |
| UC-04 | Compare actual vs predicted | Energy Analyst | FR-09, FR-10 |
| UC-05 | Run what-if prediction | Building Manager | FR-07, FR-08, FR-11 |
| UC-06 | Run simulated live replay | Building Manager | FR-12, FR-13 |
| UC-07 | Review alerts and report | Building Manager | FR-14, FR-15, FR-16 |

Full descriptions: [use_case_descriptions.md](use_case_descriptions.md).

## Functional requirements

| ID | Requirement | Priority | Increment |
|---|---|---|---|
| FR-01 | The system shall download the dataset, validate its schema (29 expected columns, parseable timestamps, no duplicates) and load all valid rows into the database; re-running shall not create duplicates. | Must | v0.2.0 |
| FR-02 | The system shall return measurements for a user-selected date range and set of variables. | Must | v0.3.0 |
| FR-03 | The dashboard shall chart appliance and lights energy over the selected range. | Must | v0.4.0 |
| FR-04 | The dashboard shall chart indoor/outdoor temperature and humidity and show min/mean/max summaries. | Must | v0.4.0 |
| FR-05 | The training pipeline shall derive time features (hour, weekday, weekend) and lag features, and split data chronologically 70/15/15. | Must | v0.5.0 |
| FR-06 | The pipeline shall train baselines (mean, persistence) and at least two models, report MAE/RMSE/R², and save the chosen model with its metrics and version. | Must | v0.5.0 |
| FR-07 | The API shall accept a set of conditions, validate it and return predicted appliance energy in Wh with the model version. | Must | v0.6.0 |
| FR-08 | Every prediction shall be stored with its inputs, source and model version, and be retrievable. | Must | v0.6.0 |
| FR-09 | The dashboard shall overlay actual and predicted energy for a selected period. | Must | v0.7.0 |
| FR-10 | The system shall compute MAE, RMSE and R² for the selected period. | Must | v0.7.0 |
| FR-11 | The dashboard shall provide a what-if form pre-filled with typical values and display the prediction. | Must | v0.8.0 |
| FR-12 | The system shall replay historical readings as a simulated live stream at a configurable speed, with start, pause and stop. | Must | v0.8.0 |
| FR-13 | During replay, the system shall predict the next-step energy for each reading and update the live chart. | Should | v0.8.0 |
| FR-14 | The system shall raise an alert when predicted or actual energy exceeds a configurable threshold (default 400 Wh). | Must | v0.9.0 |
| FR-15 | The system shall keep an alert log viewable on the dashboard. | Must | v0.9.0 |
| FR-16 | The system shall produce a summary report (trends, error metrics, alerts) for a period, exportable as CSV. | Should | v0.9.0 |

## Functional requirement specifications

Each functional requirement above, in the structured template. They describe the finished system.

### FR-01 Dataset ingestion
| Field | Specification |
|---|---|
| **Function** | Load the energy dataset into the database |
| **Description** | Downloads the dataset if it is not on the computer yet, checks it and stores its readings |
| **Inputs** | Dataset file (CSV) with 29 columns |
| **Source** | UCI Repository, or a file chosen by the Data Scientist |
| **Outputs** | Number of rows read, inserted and skipped, and the first and last timestamp; or an error message |
| **Destination** | `measurements` table (readings); command line (summary) |
| **Action** | Check the columns, timestamps, duplicates and numbers. If anything is wrong, reject the whole file. Otherwise store only the readings that are not in the database yet. |
| **Requires** | Internet access, only if the file is not on the computer |
| **Precondition** | The dataset file is in `data/raw/`, or the UCI Repository can be reached |
| **Postcondition** | Every valid reading is stored once |
| **Side effects** | The downloaded file is kept in `data/raw/`; the database tables are created if they are missing |

### FR-02 Historical measurements
| Field | Specification |
|---|---|
| **Function** | Return the measurements for a chosen period |
| **Description** | Gives the readings and their minimum, mean and maximum for the chosen variables |
| **Inputs** | Start date, end date, list of variables (optional; all variables if empty) |
| **Source** | History page or another API client; `measurements` table |
| **Outputs** | Number of readings, the readings in time order, and a summary for each variable |
| **Destination** | The page or client that sent the request |
| **Action** | Check the dates and variables, read the period, calculate the summary, and return at most 5,000 evenly spaced readings. Wrong input returns 422 and missing data returns 503. |
| **Requires** | `measurements` table |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The response describes the chosen period |
| **Side effects** | None; stored data is not changed |

### FR-03 Energy chart
| Field | Specification |
|---|---|
| **Function** | Show appliance and lights energy for a chosen period |
| **Description** | Draws both energy series on one time chart |
| **Inputs** | Start date, end date |
| **Source** | Energy Analyst (dates); measurements API (readings) |
| **Outputs** | Line chart of `appliances_wh` and `lights_wh`, in Wh per 10 minutes |
| **Destination** | History page |
| **Action** | Check the dates, request the readings, draw the chart. If the request fails, show a message instead. |
| **Requires** | Historical measurements (FR-02) |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The chart shows the chosen period |
| **Side effects** | None; stored data is not changed |

### FR-04 Temperature and humidity charts, and summaries
| Field | Specification |
|---|---|
| **Function** | Show indoor and outdoor temperature and humidity, with minimum, mean and maximum values |
| **Description** | Draws one chart for temperature and one for humidity, and a summary table for all displayed variables |
| **Inputs** | Start date, end date, indoor room |
| **Source** | Energy Analyst (dates, room); measurements API (readings, summary) |
| **Outputs** | Temperature chart (°C), humidity chart (%), table of minimum, mean and maximum |
| **Destination** | History page |
| **Action** | Request the chosen room's variables and the outdoor variables, draw both charts, and fill the table from the summary in the response |
| **Requires** | Historical measurements (FR-02) |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The charts and table describe the same period |
| **Side effects** | None; stored data is not changed |

### FR-05 Features and data split
| Field | Specification |
|---|---|
| **Function** | Prepare the data for training |
| **Description** | Calculates the model inputs from the readings and divides them into training, validation and test data |
| **Inputs** | All stored readings |
| **Source** | `measurements` table |
| **Outputs** | Model inputs and target for the what-if and next-step models, in three parts: 70% training, 15% validation, 15% test |
| **Destination** | Model training (FR-06) |
| **Action** | Calculate the hour, weekday and weekend features. For the next-step model, also calculate the last three energy values and the mean of the last six. Split the readings in time order, without shuffling. |
| **Requires** | At least 30 readings; the next-step model needs one reading every 10 minutes, without gaps |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The test data is later than the validation data, which is later than the training data; no input uses the energy value to be predicted |
| **Side effects** | None; stored data is not changed |

### FR-06 Model training and evaluation
| Field | Specification |
|---|---|
| **Function** | Train, compare and save the prediction models |
| **Description** | Trains several models for what-if and next-step prediction and keeps the best one of each |
| **Inputs** | Training, validation and test data (FR-05) |
| **Source** | Features and data split (FR-05); training command run by the Data Scientist |
| **Outputs** | Chosen models, their version, and MAE, RMSE and R² for the models and the baselines |
| **Destination** | `models/` folder (models and `metrics.json`); `model_runs` table; command line |
| **Action** | Train each model on the training data and choose the lowest MAE on the validation data. Then test the chosen model once and compare it with the baseline: the mean for what-if, the last reading for next-step. |
| **Requires** | Features and data split (FR-05) |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The chosen models, their metrics and their version are saved, and the result shows whether each model beats its baseline |
| **Side effects** | The previous `models/energy_model.joblib` and `metrics.json` are replaced, but each run keeps its own copy; the runs are recorded in MLflow |

### FR-07 Prediction request
| Field | Specification |
|---|---|
| **Function** | Predict appliance energy for given conditions |
| **Description** | Checks a set of conditions and returns the energy the what-if model predicts for them |
| **Inputs** | Date and time, lights energy, temperature and humidity at nine places, and six weather values |
| **Source** | What-if page or another API client |
| **Outputs** | Predicted energy (Wh) and the model version |
| **Destination** | The page or client that sent the request |
| **Action** | Check every value, calculate the time features, run the what-if model and return the result. Wrong input returns 422 and a missing model returns 503. |
| **Requires** | Trained what-if model (FR-06) |
| **Precondition** | A trained model is available (UC-02) |
| **Postcondition** | The client has a prediction of zero or more Wh, or a clear error |
| **Side effects** | The prediction is stored (FR-08) |

### FR-08 Stored predictions
| Field | Specification |
|---|---|
| **Function** | Store every prediction and return it on request |
| **Description** | Keeps each prediction with the information needed to explain it later |
| **Inputs** | Prediction, its inputs, source (`whatif`, `compare` or `replay`) and model version; for reading, a prediction number or a page of the list |
| **Source** | Prediction request (FR-07), comparison (FR-09) and replay (FR-13); API client (reading) |
| **Outputs** | Stored prediction, or a list of stored predictions |
| **Destination** | `predictions` table (storing); API client (reading) |
| **Action** | Check the prediction, link it to its model run and, for comparison and replay, to its reading, then store it. On request, return one prediction or a list. An unknown number returns 404. |
| **Requires** | `predictions` and `model_runs` tables |
| **Precondition** | A prediction was made, and its model run is stored |
| **Postcondition** | The prediction can be found again with its inputs, source and model version |
| **Side effects** | The database grows with each new prediction |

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
| **Requires** | Next-step model (FR-06) and stored predictions (FR-08) |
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
| **Destination** | Comparison page and report (FR-16) |
| **Action** | Calculate the three values as defined in the [comparison design](comparison_design.md), before the chart is reduced to 5,000 points |
| **Requires** | At least one reading that has a prediction |
| **Precondition** | Every compared reading has an actual and a predicted value |
| **Postcondition** | The values describe the same period as the chart |
| **Side effects** | None |

### FR-11 What-if form
| Field | Specification |
|---|---|
| **Function** | Let the user try different conditions and see the predicted energy |
| **Description** | Shows a form that is already filled in with typical values, so the user changes only what matters |
| **Inputs** | Date and time, lights energy, room temperatures and humidities, and weather values |
| **Source** | Building Manager (changes); measurements API (typical values: the mean of each variable) |
| **Outputs** | Predicted energy (Wh) and the model version |
| **Destination** | What-if page |
| **Action** | Fill in the form, check the values, send them to the prediction API and show the answer. If something fails, show a message instead. |
| **Requires** | Measurement summary (FR-02), prediction request (FR-07) |
| **Precondition** | The dataset has been loaded (UC-01) and a trained model is available (UC-02) |
| **Postcondition** | The page shows the prediction for the values in the form |
| **Side effects** | The prediction is stored with the source `whatif` (FR-08) |

### FR-12 Simulated live replay
| Field | Specification |
|---|---|
| **Function** | Replay historical readings as if they were arriving live |
| **Description** | Returns one reading at a time from a chosen start time. The replay can be paused, resumed and stopped. |
| **Inputs** | Start time, speed (1 to 600), alert threshold, and later a new status |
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
| **Outputs** | Predicted energy (Wh) |
| **Destination** | Live chart on the Replay page; `predictions` table |
| **Action** | Predict the energy from the reading's conditions and the earlier energy values, store the prediction and add it to the chart |
| **Requires** | Next-step model (FR-06), stored predictions (FR-08) |
| **Precondition** | The session is running and a trained model is available |
| **Postcondition** | The prediction and the new position are stored together |
| **Side effects** | A prediction is stored with the source `replay` |

### FR-14 High energy alert
| Field | Specification |
|---|---|
| **Function** | Raise an alert when the energy is too high |
| **Description** | Compares the actual and predicted energy of each replayed reading with a threshold |
| **Inputs** | Actual energy, predicted energy, threshold (default 400 Wh) |
| **Source** | Replay (FR-12, FR-13); Building Manager or `ALERT_THRESHOLD_WH` setting (threshold) |
| **Outputs** | No alert, or one alert with its kind (actual or predicted), value and threshold |
| **Destination** | Replay page; alert log (FR-15) |
| **Action** | Check the actual value first, then the predicted value. Raise one alert if a value is above the threshold; a value equal to it raises none. A threshold that is not a positive number is rejected. |
| **Requires** | Alert rules in the [alert rules design](alert_rules.md) |
| **Precondition** | A replay is running |
| **Postcondition** | Each replayed reading has at most one alert |
| **Side effects** | The alert is stored together with the prediction |

### FR-15 Alert log
| Field | Specification |
|---|---|
| **Function** | Show the alerts that were raised |
| **Description** | Lists the stored alerts, with the newest reading first |
| **Inputs** | Start date and end date (both optional), page of the list |
| **Source** | Building Manager (dates); `alerts` table |
| **Outputs** | Number of alerts, and for each one the reading time, kind, value and threshold |
| **Destination** | Alerts page |
| **Action** | Check the dates, read the matching alerts and show them page by page. If there are none, show a message. |
| **Requires** | `alerts` table |
| **Precondition** | None; the log is empty until a replay raises an alert |
| **Postcondition** | The page shows the alerts for the chosen period |
| **Side effects** | None; stored data is not changed |

### FR-16 Summary report and CSV export
| Field | Specification |
|---|---|
| **Function** | Summarise a chosen period and export it |
| **Description** | Combines the energy trend, the error values and the alerts of one period |
| **Inputs** | Start date, end date, format (page or CSV) |
| **Source** | Building Manager (dates, format); measurements, predictions and alerts |
| **Outputs** | Total, mean, minimum and maximum energy, values for each day, MAE, RMSE and R², and the alerts; as a page or a CSV file |
| **Destination** | Reports page; CSV file on the user's computer |
| **Action** | Check the dates, calculate the energy values, get the error values (FR-10) and the alerts (FR-15), then show or export the report. Without a trained model, the error values are left empty. |
| **Requires** | Historical measurements (FR-02), error values (FR-10), alert log (FR-15) |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The report and the CSV file contain the same values for the same period |
| **Side effects** | Predictions that are missing for the period are stored with the source `compare` |

## Non-functional requirements

| ID | Category | Requirement | Verification |
|---|---|---|---|
| NFR-01 | Performance | A history query for one month returns in < 2 s on a laptop; charts downsample above 5,000 points. | Integration test with timing |
| NFR-02 | Performance | A single `/api/predict` call returns in < 500 ms (model cached in memory). | Integration test |
| NFR-03 | Reliability | Invalid input returns HTTP 422 with field errors; a missing model returns 503; the API never crashes on bad input. | API tests |
| NFR-04 | ML quality | The next-step model beats persistence and the what-if model beats the mean baseline on the test set (MAE). | Training command + metrics report |
| NFR-05 | Maintainability | Code is layered (api / services / models) and every working increment ships with passing automated tests. | Code review, CI run |
| NFR-06 | Portability | Runs from README instructions on a clean Windows/macOS/Linux machine with Python 3.11+. | Clean-machine run before v1.0.0 |
| NFR-07 | Data governance | The full dataset and secrets are never committed; the dataset licence (CC BY 4.0) is credited. | PR checklist |
| NFR-08 | Traceability | Each requirement maps to design, code and tests in `docs/traceability_matrix.md`. | Review at each tag |
