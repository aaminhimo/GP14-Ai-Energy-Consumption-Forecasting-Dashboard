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
| [Use case diagram](uml/use%20case/usecase.svg) | Energy Manager, Administrator and UCI Repository with use cases UC-01…UC-07 |
| [Use case descriptions](docs/requirements.md#use-cases) | Short description of each use case |
| [C4 L1: System Context](docs/architecture/c4_context.md) | Users, the dashboard and the UCI data source |
| [C4 L2: Containers](docs/architecture/c4_container.md) | Web dashboard, backend API, ingestion job, training pipeline, SQLite DB, model store |
| [Sequence diagrams SD-01…SD-05](docs/architecture/sequence_diagrams.md) | Ingest/train, history, what-if, compare, replay + alerts across the containers |
| [Class diagram: data ingestion](uml/class/class_ingestion.svg) | Classes that download, validate and store the dataset |
| [Class diagram: prediction](uml/class/class_prediction.svg) | Classes of the prediction service |
| [DFD Level 0](uml/data%20flow%20diagrams/dfd_level0.svg) | The system as one process with its external entities and data flows |
| [DFD Level 1](uml/data%20flow%20diagrams/dfd_level1.svg) | Main processes 1.0–8.0 and data stores D1–D4 |
| [ERD](docs/architecture/data_model.md) | measurements, predictions, model_runs, replay_sessions, alerts |
| [Dataset analysis](docs/dataset/dataset_analysis.md) | Data quality, target distribution, daily profile, baselines |

Activity, state, component and deployment diagrams are planned in the incremental development plan.

## 4. Repository structure

| Folder | Contents |
|---|---|
| `docs/` | Project description, requirements, incremental plan, architecture, traceability matrix, ML pipeline; `architecture/` (one page per diagram) and `dataset/` |
| `uml/` | Editable diagram sources (`c4/`, `sequence/`, `data/`, `class/`, `charts/` as `.mmd`), diagrams in `use case/`, `data flow diagrams/` and `class/`, and rendered images in `rendered/` |
| `src/` | Application source, produced through the coding agent from v0.2.0 on (setup and ingestion so far) |
| `tests/` | Unit, component, integration and system tests (from v0.2.0 on) |
| `data/` | Download instructions ([data/README.md](data/README.md)) and a 432-row sample; the full dataset is not committed |
| `prompts/` | One Markdown record per coding-agent task |
| `config/`, `models/` | Configuration files and saved model artifacts (from later versions) |

## 5. Incremental development

| Version | Capability | Status |
|---|---|---|
| `v0.1.0-design` | Design baseline: requirements, use cases, C4 L1/L2, sequence, class, DFD and ERD diagrams, dataset analysis | Tagged |
| `v0.1.0` | Project setup: folder layout, dependencies, config, environment check | Merged, tag pending |
| `v0.2.0` | Data ingestion job | Merged, tag pending |
| `v0.3.0` | Measurements API | Planned |
| `v0.4.0` | History dashboard | Planned |
| `v0.5.0` | ML training pipeline | Planned |
| `v0.6.0` | Prediction API | Planned |
| `v0.7.0` | Actual vs predicted comparison | Planned |
| `v0.8.0` | What-if and simulated live replay | Planned |
| `v0.9.0` | Alerts and reporting | Planned |
| `v1.0.0` | Final integrated release | Planned |

Each working version has a `-design` checkpoint before it. Full plan: [incremental development plan](docs/incremental_development_plan.md).

## 6. Contributions

Commit counts from `git shortlog -sn --all --no-merges` on 16 Dec 2026, all of each member's Git identities combined. The count alone does not measure contribution quality.

| Member | Main responsibility | Commits | Main contributions (pull requests) |
|---|---|---|---|
| Mohammad Wadi | Data layer: ingestion, database, data API, ERD/DFD, data tests | 28 | C4 context/container, sequence diagrams and ERD (#5); ML pipeline and dataset analysis (#11); use case diagram and DFD L0/L1 (#12, #16); prediction class diagram (#16); data sample (#15); prompt records (#14); main reset (#4) |
| Kareem Qasmiya | Frontend dashboard, use case descriptions, UI/system tests | 22 | Requirements and traceability matrix (#10); data ingestion class diagram (#17); requirements prompt record (#18); first design baseline, later reset (#3) |
| Mohammad Harbieh | ML pipeline and prediction service, model tests | 1 | Incremental development plan (#13) |
| Amin Himo | Architecture/UML, documentation, traceability, repo admin | 8 | Project description (#6); architecture overview and diagram pages (#7); repository administration |

## Run the project

Needs Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Download the [UCI dataset](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction) and put `energydata_complete.csv` in `data/raw/`. Then:

```bash
python scripts/check_env.py
pytest
uvicorn src.backend.app.main:app --reload
```

Open http://localhost:8000/api/health.

## Run with Docker

    docker compose up --build

Then open http://localhost:8000/api/health. To load the dataset:

    docker compose run --rm app python -m src.backend.ingest.loader

## Data versioning (DVC)

The dataset version is recorded in `data/raw/energydata_complete.csv.dvc`. No DVC remote is set up; the ingestion loader downloads the data.

    pip install -r requirements-dev.txt
    dvc status
