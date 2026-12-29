# GP14 – AI Energy Consumption Forecasting Dashboard

## 1. Group information

| | |
|---|---|
| Group | **GP14** |
| Case study | AI Energy Consumption Forecasting Dashboard |
| Course | CS13477 Software Engineering, Fall 2026 (PSUT) |
| Instructor | Dr. Samer El Kababji |

| Member | Student ID |
|---|---|
| Mohammad Wadi | 20230719 |
| Kareem Qasmiya | 20230035 |
| Mohammad Harbieh | 20230440 |
| Amin Himo | 20231238 |

## 2. Project overview

- **System purpose:** analyse building and environmental measurements and predict appliance energy use (Wh).
- **Expected final outcome:** a web dashboard showing historical measurements, predicted consumption, actual-vs-predicted comparison, what-if and simulated live predictions, alerts and reports.
- **Main technology/tools:** Python 3.11, FastAPI, SQLAlchemy/SQLite, pandas, scikit-learn, HTML/JS + Plotly.js, pytest; Mermaid and SVG diagrams; coding agents: Claude Code (Claude Opus 5.5) and ChatGPT.
- **Dataset:** [UCI Appliances Energy Prediction](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction) (CC BY 4.0), 19,735 rows at 10-minute steps.

## 3. Architecture and diagrams

| Diagram | Description |
|---|---|
| [Architecture overview](docs/architecture.md) | Summary of the architecture and links to every diagram page |
| [Use case diagram](uml/use%20case/usecase.svg) | Data Scientist, Energy Analyst, Building Manager and UCI Repository with use cases UC-01…UC-07 |
| [Use case descriptions](docs/use_case_descriptions.md) | Main and alternative flows of each use case |
| [C4 L1: System Context](docs/architecture/c4_context.md) | Users, the dashboard and the UCI data source |
| [C4 L2: Containers](docs/architecture/c4_container.md) | Web dashboard, backend API, ingestion job, training pipeline, SQLite DB, model store |
| [C4 L3: Backend components](docs/architecture/c4_component.md) | Routers, services, model store and database access |
| [Deployment view](docs/architecture/deployment.md) | The app in one Docker container, with its data and models |
| [Sequence diagrams SD-01…SD-05](docs/architecture/sequence_diagrams.md) | Ingest/train, history, what-if, compare, replay + alerts across the containers |
| [Class diagram: data ingestion](uml/class/class_ingestion.svg) | Classes that download, validate and store the dataset |
| [Class diagram: training](uml/rendered/class_training.svg) | Classes and functions that train the models |
| [Class diagram: prediction](uml/rendered/class_prediction_v0.6.0.svg) | Classes of the prediction service |
| [Activity diagram: comparison](uml/rendered/activity_compare.svg) | Steps of the actual and predicted comparison |
| [State diagram: replay](docs/whatif_replay_design.md#replay-states) | States of a replay session |
| [DFD Level 0](uml/data%20flow%20diagrams/dfd_level0.svg) | The system as one process with its external entities and data flows |
| [DFD Level 1](uml/data%20flow%20diagrams/dfd_level1.svg) | Main processes 1.0–8.0 and data stores D1–D4 |
| [ERD](docs/architecture/data_model.md) | measurements, predictions, model_runs, replay_sessions, alerts |
| [Dataset analysis](docs/dataset/dataset_analysis.md) | Data quality, target distribution, daily profile, baselines |

## 4. Repository structure

| Folder | Contents |
|---|---|
| `docs/` | Project description, requirements, incremental plan, architecture, traceability matrix, ML pipeline, testing, one design page for each version; `architecture/` (one page per diagram) and `dataset/` |
| `uml/` | Editable diagram sources (`c4/`, `sequence/`, `data/`, `class/`, `state/`, `charts/` as `.mmd`; `activity/` and `ui/` as `.drawio`), diagrams in `use case/`, `data flow diagrams/` and `class/`, and rendered images in `rendered/` |
| `src/` | Application source, produced through the coding agents: `backend/`, `ml/` and `frontend/` |
| `tests/` | Unit, component, integration and system tests; see [testing.md](docs/testing.md) |
| `data/` | Download instructions ([data/README.md](data/README.md)) and a 432-row sample; the full dataset is not committed |
| `prompts/` | One Markdown record per coding-agent task |
| `config/`, `models/` | Example settings, and the trained model (created by the training command, not committed) |

## 5. Incremental development

| Version | Capability | Status |
|---|---|---|
| `v0.1.0-design` | Design baseline: requirements, use cases, C4 L1/L2, sequence, class, DFD and ERD diagrams, dataset analysis | Tagged |
| `v0.1.0` | Project setup: folder layout, dependencies, config, environment check | Tagged |
| `v0.2.0` | Data ingestion job | Tagged |
| `v0.3.0` | Measurements API | Tagged |
| `v0.4.0` | History dashboard | Tagged |
| `v0.5.0` | ML training pipeline | Tagged |
| `v0.6.0` | Prediction API | Tagged |
| `v0.7.0` | Actual vs predicted comparison | Tagged |
| `v0.8.0` | What-if and simulated live replay | Tagged |
| `v0.9.0` | Alerts and reporting | Tagged |
| `v1.0.0` | Final integrated release | This release |

Each working version has a `-design` checkpoint before it. Full plan: [incremental development plan](docs/incremental_development_plan.md).

## 6. Contributions

Commit counts from `git shortlog -sn --remotes --no-merges` on 29 Dec 2026, all of each member's Git identities combined. The count alone does not measure contribution quality.

| Member | Main responsibility | Commits | Main contributions (pull requests) |
|---|---|---|---|
| Mohammad Wadi | Data layer: ingestion, database, data API, ERD/DFD, data tests | 42 | C4 context/container, sequence diagrams and ERD (#5); dataset analysis (#11); use case diagram and DFDs (#12, #16); ingestion (#20, #21); model features (#24); Docker (#26); measurements API (#36); data designs and diagrams (#35, #38, #40); dataset versioning with DVC (#62); corrected DFDs (#69); clean-computer test (#71) |
| Kareem Qasmiya | Frontend dashboard, comparison, replay backend, use case descriptions, UI/system tests | 35 | Requirements and traceability matrix (#10); ingestion class diagram (#17); use case descriptions (#31); history dashboard (#45, #46); comparison (#48, #54); replay backend (#53, #55); corrected use case diagram (#65); requirement specifications (#67); review records (#70, #73) |
| Mohammad Harbieh | ML pipeline and prediction service, model tests | 16 | Incremental development plan (#13); model training (#27, #28, #29, #30); prediction API (#47, #49); MLflow evidence (#52) |
| Amin Himo | Setup, what-if and replay pages, alerts and reports, architecture, testing document, release, repo admin | 54 | Project description (#6); architecture pages (#7); project setup (#22); component and deployment diagrams (#32, #63); alert rules (#33, #34); page layout and replay contract (#37); what-if and replay design (#43); what-if page (#56); replay page (#57); alert log and report (#58, #59, #60); testing page (#61); README and traceability (#64, #68, #72) |

## Run the project

Needs Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Load the [UCI dataset](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction) (downloaded automatically the first time) and train the models, which takes a few minutes:

```bash
python -m src.backend.ingest.loader
python -m src.ml.train
```

Check the setup, run the tests and start the app:

```bash
python scripts/check_env.py
python -m pytest
python -m uvicorn src.backend.app.main:app
```

Open http://localhost:8000. The API documentation is at http://localhost:8000/docs.

## Run with Docker

    docker compose up --build

The first time, open a second terminal, load the dataset and train the models, then restart the app so that it loads the new model:

    docker compose run --rm app python -m src.backend.ingest.loader
    docker compose run --rm app python -m src.ml.train
    docker compose restart app

Then open http://localhost:8000.

## Data versioning (DVC)

The dataset version is recorded in `data/raw/energydata_complete.csv.dvc`. No DVC remote is set up; the ingestion loader downloads the data.

    pip install -r requirements-dev.txt
    dvc status
