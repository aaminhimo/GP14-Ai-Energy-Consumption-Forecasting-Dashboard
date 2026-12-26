# C4 Level 3: Backend Components

> Source: [`uml/c4/c4_component.mmd`](../../uml/c4/c4_component.mmd). Dashed boxes are planned and not yet in `main`.

```mermaid
%% C4 Level 3 - Components of the Backend API. Dashed = planned, not yet in main.
flowchart TB
  web["Web Dashboard<br/>src/frontend"]:::planned
  subgraph api["Backend API (FastAPI)"]
    main["app/main.py<br/>app + /api/health"]
    cfg["app/config.py<br/>settings"]
    subgraph routers["app/api (routers)"]
      r1["measurements.py"]:::planned
      r2["predictions.py"]:::planned
      r3["compare.py"]:::planned
      r4["replay.py"]:::planned
      r5["alerts.py"]:::planned
      r6["reports.py"]:::planned
    end
    subgraph services["app/services"]
      s1["prediction_service.py"]:::planned
      s2["replay_service.py"]:::planned
      s3["alert_service.py"]:::planned
      s4["report_service.py"]:::planned
    end
    orm["app/models.py + db.py<br/>ORM"]
    ms["ml/model_store.py"]:::planned
    feat["ml/features.py"]
  end
  db[("SQLite<br/>data/energy.db")]
  art[("models/<br/>model + metrics")]:::planned

  web -->|JSON over HTTP| main
  main --> routers
  main --> cfg
  r1 --> orm
  r2 --> s1
  r3 --> s1
  r4 --> s2
  r5 --> orm
  r6 --> s4
  s2 --> s1
  s2 --> s3
  s2 --> orm
  s3 --> cfg
  s4 --> orm
  s1 --> feat
  s1 --> ms
  s1 --> orm
  ms --> art
  orm --> db

  classDef planned stroke-dasharray:5 5
```
