# Features (FR-05): how to use `src/ml/features.py`

```python
from src.backend.app.db import make_engine
from src.ml.features import build_features, load_measurements

frame = load_measurements(make_engine())
X, y = build_features(frame, "what_if")     # or "next_step"
```

| Mode | Features | Rows from the full dataset |
|---|---|---|
| `what_if` | 25 conditions (`lights_wh` and 24 sensor/weather columns) + 5 time features = 30 | 19,735 |
| `next_step` | the same 30 + `lag_1`, `lag_2`, `lag_3`, `rolling_mean_6` = 34 | 19,729 |

- Target: `appliances_wh` of the same row. Column order: `feature_names(mode)`.
- Lags and the rolling mean use earlier readings only.
- For a what-if request, pass one row with `timestamp` and the 25 conditions; `y` is `None`.
- The 70/15/15 chronological split, scaling, log transform, models and metrics belong to the training code.

## Open point to agree (training and replay)
As written in `ml_pipeline.md`, `next_step` uses the conditions of the same 10 minutes as the target.
For a forecast made before that interval ends, those conditions would have to come from the previous row.
Decide which is meant before training, and update `ml_pipeline.md` if it changes.
