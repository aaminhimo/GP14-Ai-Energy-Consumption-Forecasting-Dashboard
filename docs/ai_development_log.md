# AI Development Log
Group 14

| Version | Agent | Prompt file | Changed modules | Pull request | Issues / corrections | Reviewer and findings |
|---|---|---|---|---|---|---|
| v0.1.0 (setup) | Claude | `prompts/v0.1.0-setup.md` | `src/backend/app/`, `scripts/`, `config/` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/22 | Python not recognized on Amin's PC; setup tests passed on Mohammad Wadi's PC. | Review pending |
| v0.2.0 (ingestion) | Claude | `prompts/v0.2.0-ingestion.md` | `src/backend/ingest/`, `src/backend/app/db.py`, `models.py`, `tests/` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/20 and /pull/21 | Merged before setup, so it could not run until pull request 22. 15 tests passed; 19,735 rows loaded in Docker. | Review pending |
| v0.5.0 (features) | Claude | `prompts/v0.5.0-features.md` | `src/ml/features.py`, `tests/unit/test_features.py` | https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/24 | Next-step target timing still to be agreed. | Review pending |
| v0.1.0 (Docker) | Claude | `prompts/v0.1.0-docker.md` | `Dockerfile`, `docker-compose.yml` | Pending | None found; build and data load worked. | Pending |