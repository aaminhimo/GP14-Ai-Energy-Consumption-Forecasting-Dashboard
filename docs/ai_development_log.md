# AI Development Log
Group 14

| Version | Agent | Prompt file | Changed modules | Pull request | Issues / corrections | Reviewer and findings |
|---|---|---|---|---|---|---|
| v0.1.0 (setup) | Claude | `prompts/v0.1.0-setup.md` | `src/backend/app/`, `scripts/`, `config/` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/22 | Python was not installed on Amin's PC; installed Python 3.11.9. Then 15 tests passed, check_env passed, 19,735 rows loaded, and `/api/health` returned 200. | Review pending. |
| v0.2.0 (ingestion) | Claude | `prompts/v0.2.0-ingestion.md` | `src/backend/ingest/`, `src/backend/app/db.py`, `models.py`, `tests/` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/20 and /pull/21 | Merged before setup, so it could not run until pull request 22. 15 tests passed; 19,735 rows loaded in Docker. | Review pending. |
| v0.5.0 (features) | Claude | `prompts/v0.5.0-features.md` | `src/ml/features.py`, `tests/unit/test_features.py` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/24 | Next-step target timing still to be agreed. | Review pending. |
| v0.1.0 (Docker) | Claude | `prompts/v0.1.0-docker.md` | `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `README.md` | Pending | Initial Compose command was run outside the project directory; corrected by running it from the D: project directory. Docker build and data ingestion succeeded, processing 19,735 records. | Pending. |
| v0.1.0 (use cases) | Claude Code | `prompts/v0.1.0-use-cases.md` | `docs/use_case_descriptions.md`, `docs/requirements.md` | Pending | Descriptions were missing and have been added. The agent also changed teammates' files; those changes were removed before the commit. | Review pending (Amin Himo). |
| v0.9.0 (alert rules) | Claude | `prompts/v0.9.0-alert-rules.md` | `src/backend/app/services/alert_service.py`, `config.py`, `tests/unit/test_alert_rules.py` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/34 | 33 tests passed on Amin's PC; no corrections needed. | Review pending. |
| v0.8.0 (design) | Claude | `prompts/v0.8.0-design.md` | `docs/whatif_replay_design.md`, `uml/state/` | Pending | Pending | Pending |
