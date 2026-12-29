# C4 Level 3: Backend Components

> Source: [`uml/c4/c4_component.mmd`](../../uml/c4/c4_component.mmd) · Rendered: [`uml/rendered/c4_component.png`](../../uml/rendered/c4_component.png) · Version: v1.0.0

```mermaid
%% C4 Level 3 - Components of the Backend API, as built in v0.9.0
flowchart LR
  web["Web Dashboard<br/>src/frontend<br/>sends JSON over HTTP"]
  subgraph api["Backend API (FastAPI): app/main.py"]
    subgraph routers["app/api (routers)"]
      r1["measurements.py"]
      r2["predictions.py"]
      r3["compare.py"]
      r4["replay.py"]
      r5["alerts.py"]
      r6["reports.py"]
    end
    subgraph services["app/services"]
      s0["measurement_service.py"]
      s1["prediction_service.py"]
      s5["comparison_service.py"]
      s2["replay_service.py"]
      s3["alert_service.py"]
      s4["report_service.py"]
    end
    ms["ml/model_store.py<br/>loads the model once"]
    feat["ml/features.py<br/>model features"]
    orm["app/models.py + db.py<br/>ORM"]
  end
  db[("SQLite<br/>data/energy.db")]
  art[("models/<br/>model + metrics")]

  web --> r1 & r2 & r3 & r4 & r5 & r6
  r1 --> s0
  r2 --> s1
  r3 --> s5
  r4 --> s2
  r5 --> s3
  r6 --> s4
  s2 --> s1
  s2 --> s3
  s5 --> s0
  s5 --> s1
  s4 --> s0
  s4 --> s5
  s4 --> s3
  s1 --> ms
  s1 --> feat
  s0 --> orm
  s1 --> orm
  s2 --> orm
  s3 --> orm
  s5 --> orm
  ms --> art
  orm --> db
```

- Each router only checks the request and turns errors into HTTP answers. The logic is in the services.
- The report reuses the comparison service, so the Reports and Comparison pages show the same error values.
- `app/config.py` (settings) and `app/schemas.py` (request and response formats) are used by many modules, so they are left out to keep the diagram readable.
