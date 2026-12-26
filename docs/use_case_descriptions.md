# Use Case Descriptions

> GP14 · Owner: Kareem Qasmiya (20230035)
> Use case IDs, actors and requirement IDs are the ones defined in [requirements.md](requirements.md). Interactions are shown in the [sequence diagrams](architecture/sequence_diagrams.md).

Each table gives the actors, description, data, stimulus and response of a use case, followed by its conditions, main flow and alternative flows.

| ID | Use case | Primary actor | Version |
|---|---|---|---|
| [UC-01](#uc-01-ingest-dataset) | Ingest dataset | Data Scientist | v0.2.0 |
| [UC-02](#uc-02-train-and-evaluate-model) | Train and evaluate model | Data Scientist | v0.5.0 |
| [UC-03](#uc-03-view-historical-measurements) | View historical measurements | Energy Analyst | v0.4.0 |
| [UC-04](#uc-04-compare-actual-vs-predicted) | Compare actual vs predicted | Energy Analyst | v0.7.0 |
| [UC-05](#uc-05-run-what-if-prediction) | Run what-if prediction | Building Manager | v0.8.0 |
| [UC-06](#uc-06-run-simulated-live-replay) | Run simulated live replay | Building Manager | v0.8.0 |
| [UC-07](#uc-07-review-alerts-and-report) | Review alerts and report | Building Manager | v0.9.0 |

## UC-01 Ingest dataset

| Field | Description |
|---|---|
| **Actors** | Data Scientist (primary), UCI Repository (external system) |
| **Description** | The Data Scientist loads the public energy dataset into the system's database. |
| **Data** | `energydata_complete.csv`: 19,735 readings at 10-minute steps, 29 columns |
| **Stimulus** | The Data Scientist runs the ingestion command. |
| **Response** | A summary of rows read, inserted and skipped, and the first and last timestamps |
| **Precondition** | The dataset file is in `data/raw/`, or the UCI Repository can be reached |
| **Postcondition** | Every valid reading is stored once in the database |
| **Requirements / design** | FR-01 · SD-01 |

**Main flow**
1. The Data Scientist runs the ingestion command.
2. The system uses the local dataset file, or downloads it if it is missing.
3. The system checks the columns, timestamps and duplicates, and drops the two random columns `rv1` and `rv2`.
4. The system stores the readings that are not already in the database.
5. The system shows the summary.

**Alternative flows**
- **2a. Download fails:** the system shows an error and stores nothing.
- **3a. File is invalid:** the system lists the problems and stores nothing.
- **4a. Data is already loaded:** the system skips the existing readings, so no duplicates are created.

## UC-02 Train and evaluate model

| Field | Description |
|---|---|
| **Actors** | Data Scientist |
| **Description** | The Data Scientist trains the prediction models, compares them with simple baselines and saves the best ones. |
| **Data** | Stored measurements, time features and lag features |
| **Stimulus** | The Data Scientist runs the training command. |
| **Response** | The selected models, with MAE, RMSE and R² for each model and its baseline |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The selected models, their metrics and their version are saved |
| **Requirements / design** | FR-05, FR-06, NFR-04 · SD-01 |

**Main flow**
1. The Data Scientist runs the training command.
2. The system reads the measurements in time order and builds the features.
3. The system splits the data by time: 70% training, 15% validation, 15% test.
4. The system trains the candidate models and selects the one with the lowest validation MAE for each prediction mode.
5. The system evaluates the selected models and their baselines on the test data.
6. The system saves the models, metrics and version, and shows the results.

**Alternative flows**
- **2a. Not enough data:** the system asks the Data Scientist to load the dataset first.
- **5a. A model does not beat its baseline:** the system reports that the acceptance check failed.

## UC-03 View historical measurements

| Field | Description |
|---|---|
| **Actors** | Energy Analyst |
| **Description** | The Energy Analyst explores past energy use, temperature and humidity for a chosen period. |
| **Data** | Start and end of the period, selected variables, stored measurements |
| **Stimulus** | The Energy Analyst opens the History page and chooses a date range and variables. |
| **Response** | Charts for the period, and the minimum, mean and maximum of each variable |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The requested period is displayed; no data is changed |
| **Requirements / design** | FR-02, FR-03, FR-04, NFR-01 · SD-02 |

**Main flow**
1. The Energy Analyst opens the History page.
2. The Energy Analyst chooses a date range and variables.
3. The system checks the date range and reads the matching measurements.
4. The system shows the energy, temperature and humidity charts.
5. The system shows the minimum, mean and maximum values.

**Alternative flows**
- **3a. Date range is invalid:** the system shows a message and asks for another range.
- **3b. No measurements in the range:** the system shows that there is no data for the period.
- **3c. More than 5,000 points:** the system reduces the number of points before drawing the charts.

## UC-04 Compare actual vs predicted

| Field | Description |
|---|---|
| **Actors** | Energy Analyst |
| **Description** | The Energy Analyst checks how close the model's predictions are to the measured energy use. |
| **Data** | Start and end of the period, measured energy, predicted energy |
| **Stimulus** | The Energy Analyst opens the Comparison page and chooses a period. |
| **Response** | One chart with actual and predicted energy, and the MAE, RMSE and R² for the period |
| **Precondition** | The dataset has been loaded (UC-01) and a trained model is available (UC-02) |
| **Postcondition** | The comparison is displayed, and any new predictions are stored |
| **Requirements / design** | FR-08, FR-09, FR-10 · SD-04 |

**Main flow**
1. The Energy Analyst opens the Comparison page and chooses a period.
2. The system reads the measurements and the stored predictions for the period.
3. The system predicts any missing values and stores them.
4. The system calculates MAE, RMSE and R².
5. The system shows the chart and the error values.

**Alternative flows**
- **1a. Period is invalid:** the system shows a message and asks for another period.
- **2a. No measurements in the period:** the system shows that there is nothing to compare.
- **3a. No model is available:** the system shows that the model is unavailable.

## UC-05 Run what-if prediction

| Field | Description |
|---|---|
| **Actors** | Building Manager |
| **Description** | The Building Manager enters possible conditions and sees the appliance energy the model predicts for them. |
| **Data** | Date and time, temperatures, humidity, weather and lights energy |
| **Stimulus** | The Building Manager submits the what-if form. |
| **Response** | The predicted energy in Wh and the model version used |
| **Precondition** | A trained model is available (UC-02) |
| **Postcondition** | The prediction is stored with its inputs, source and model version |
| **Requirements / design** | FR-07, FR-08, FR-11, NFR-02, NFR-03 · SD-03 |

**Main flow**
1. The Building Manager opens the What-if page.
2. The system shows a form filled with typical values.
3. The Building Manager changes the values and submits the form.
4. The system checks the values and predicts the energy use.
5. The system stores the prediction and shows the result.

**Alternative flows**
- **4a. A value is missing or invalid:** the system highlights the field and makes no prediction.
- **4b. No model is available:** the system shows that the model is unavailable.

## UC-06 Run simulated live replay

| Field | Description |
|---|---|
| **Actors** | Building Manager |
| **Description** | The Building Manager plays historical readings as if they were arriving live, with a prediction for each one. |
| **Data** | Start time, speed, alert threshold, historical readings |
| **Stimulus** | The Building Manager starts a replay. |
| **Response** | A live chart that updates with each reading and its prediction |
| **Precondition** | The dataset has been loaded (UC-01) and a trained model is available (UC-02) |
| **Postcondition** | The replay is paused or finished, and its predictions are stored |
| **Requirements / design** | FR-08, FR-12, FR-13 · SD-05 |

**Main flow**
1. The Building Manager chooses a start time, speed and alert threshold, and starts the replay.
2. The system creates a replay session.
3. The system reads the next measurement and predicts its energy use.
4. The system stores the prediction and updates the live chart.
5. Steps 3 and 4 repeat until the readings end or the Building Manager stops the replay.

**Alternative flows**
- **1a. A setting is invalid:** the system shows a message and does not start the replay.
- **1b. No model is available:** the system shows that the model is unavailable.
- **5a. Pause:** the system keeps the current position, and the Building Manager can continue from there.

**Extension point:** after step 3, if the actual or predicted energy is above the threshold, the system raises an alert (UC-07).

## UC-07 Review alerts and report

| Field | Description |
|---|---|
| **Actors** | Building Manager |
| **Description** | The Building Manager reviews high-consumption alerts and gets a summary report for a period. |
| **Data** | Alert threshold (400 Wh by default), stored alerts, start and end of the report period |
| **Stimulus** | A reading goes above the threshold during a replay, or the Building Manager opens the Alerts or Report page. |
| **Response** | An alert message, the alert log, or a report that can be exported as CSV |
| **Precondition** | The dataset has been loaded (UC-01); alerts also need a replay (UC-06) |
| **Postcondition** | New alerts are stored in the log; the report is displayed or exported |
| **Requirements / design** | FR-14, FR-15, FR-16 · SD-05 (alerts) |

**Main flow: alerts**
1. During a replay, the actual or predicted energy goes above the threshold.
2. The system stores the alert and shows it on the dashboard.
3. The Building Manager opens the alert log and reviews the time, value and threshold.

**Main flow: report**
1. The Building Manager chooses a period and requests the report.
2. The system shows the trends, error values and alerts for the period.
3. The Building Manager exports the report as a CSV file.

**Alternative flows**
- **Alerts 3a. No alerts:** the system shows an empty log.
- **Report 1a. Period is invalid:** the system shows a message and asks for another period.
- **Report 2a. No data in the period:** the system shows that there is nothing to report.
