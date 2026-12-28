# What-if and replay design (v0.8.0)

Requirements: FR-11, FR-12, FR-13. Use cases: UC-05, UC-06. Replay API: [api_contract.md](api_contract.md).

## What-if page (`src/frontend/whatif.html`, `whatif.js`)
- Form: date and time, lights (Wh), temperature and humidity for rooms 1-9, outdoor weather.
- Pre-filled with typical values (means from `/api/measurements/summary`).
- Result: predicted Wh and model version.
- Missing or invalid value: highlight the field and send nothing. No model (`503`): show "model unavailable".

Request, as built in the [prediction API](prediction_api_design.md):
`POST /api/predict {"timestamp": "...", "conditions": {<25 condition columns>}}`
returning `{"predicted_wh": 0.0, "unit": "Wh", "model_version": "..."}`.

## Replay page (`src/frontend/replay.html`, `replay.js`)
- Inputs: start time, speed (default 60), threshold (default 400 Wh).
- Buttons: Start, Pause/Resume, Stop. Live Plotly chart of actual and predicted Wh.
- Alert banner when the response contains `alert`.
- The page requests the next reading every `600 / speed` seconds only while running.

## Replay states
```mermaid
%% Replay session states (FR-12, FR-13); status values match the ERD
stateDiagram-v2
  [*] --> running : POST /api/replay
  running --> running : GET next (reading available)
  running --> paused : PATCH status=paused
  paused --> running : PATCH status=running
  running --> finished : end of data or PATCH status=finished
  paused --> finished : PATCH status=finished
  finished --> [*]
```

## Details settled while building
- The pages use the real prediction and replay APIs. The sample data that was planned here was not needed.
- Humidity must be from 0 to 100. Lights, pressure, wind speed and visibility cannot be negative.
- The next reading is requested only after the previous answer has arrived, so two requests never overlap.
- If the server cannot be reached, the replay pauses and can be resumed.
- Readings with an alert are circled on the chart.

## Test plan
Files: `tests/system/test_whatif_page.py` and `tests/system/test_replay_page.py`.

| Test | Expected |
|---|---|
| Open What-if | Form is pre-filled |
| Submit valid values | Predicted Wh and model version shown |
| Submit an empty or non-numeric value | Field highlighted, no request |
| Model unavailable | Clear message |
| Start replay | Chart gains one point per interval |
| Pause, then resume | Chart stops, then continues without repeats |
| Stop, or reach end of data | No further requests |
| Reading above threshold | Alert banner shown |
| Server cannot be reached during a replay | Replay pauses with a message, and can be resumed |
