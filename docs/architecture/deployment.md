# Deployment View

> Source: [`uml/c4/c4_deployment.mmd`](../../uml/c4/c4_deployment.mmd). Rendered: [`uml/rendered/c4_deployment.png`](../../uml/rendered/c4_deployment.png) · Version: v1.0.0. Run with `docker compose up --build`.

```mermaid
%% Deployment view: one Docker container on the user's machine (docker-compose.yml)
flowchart TB
  subgraph host["User's computer"]
    browser["Web browser"]
    subgraph docker["Docker Engine"]
      subgraph c["Container: app (python:3.11-slim)"]
        app["Uvicorn + FastAPI<br/>port 8000"]
        cli["CLI jobs, run on demand<br/>ingestion, training"]
      end
    end
    data[("./data<br/>raw CSV, energy.db")]
    models[("./models<br/>model + metrics")]
  end
  uci["UCI ML Repository"]

  browser -->|"HTTP localhost:8000"| app
  app -->|"volume /app/data"| data
  app -->|"volume /app/models"| models
  cli --> data
  cli --> models
  cli -->|"HTTPS download"| uci
```

`data/` and `models/` are volumes, so they survive container restarts.
