# v0.4.0 History dashboard design

Owner: Kareem Qasmiya. Requirements: FR-03, FR-04, NFR-01, NFR-03. Related: UC-03, SD-02.
Uses: [measurements API](measurements_api_design.md), [page layout agreement](api_contract.md).

**Question this version answers:** can a user explore the historical data?

## Scope
In this version: the History page, and the navigation bar and style shared by every page.
Not in this version: the Comparison, What-if, Replay, Alerts and Reports pages.

## Requirement specifications

### FR-03 Energy chart
| Field | Specification |
|---|---|
| **Function** | Show appliance and lights energy for a chosen period |
| **Description** | Draws both energy series on one time chart |
| **Inputs** | Start date, end date |
| **Source** | Energy Analyst (dates); measurements API (readings) |
| **Outputs** | Line chart of `appliances_wh` and `lights_wh`, in Wh per 10 minutes |
| **Destination** | History page |
| **Action** | Check the dates, request the readings, draw the chart. If the request fails, show a message instead. |
| **Requires** | `GET /api/measurements` (v0.3.0) |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The chart shows the chosen period |
| **Side effects** | None; stored data is not changed |

### FR-04 Temperature and humidity charts, and summaries
| Field | Specification |
|---|---|
| **Function** | Show indoor and outdoor temperature and humidity, with minimum, mean and maximum values |
| **Description** | Draws one chart for temperature and one for humidity, and a summary table for all displayed variables |
| **Inputs** | Start date, end date, indoor room |
| **Source** | Energy Analyst (dates, room); measurements API (readings, summary) |
| **Outputs** | Temperature chart (°C), humidity chart (%), table of min, mean and max |
| **Destination** | History page |
| **Action** | Request the chosen room's variables and the outdoor variables, draw both charts, and fill the table from the `summary` in the response |
| **Requires** | `GET /api/measurements` (v0.3.0) |
| **Precondition** | The dataset has been loaded (UC-01) |
| **Postcondition** | The charts and table describe the same period |
| **Side effects** | None; stored data is not changed |

## Page layout

![History page layout](../uml/rendered/history_layout.svg)

Editable source: [`uml/ui/history_layout.drawio`](../uml/ui/history_layout.drawio)

| Area | Content |
|---|---|
| Navigation bar | History, Comparison, What-if, Replay, Alerts, Reports. The current page is highlighted. Pages that are not built yet are shown greyed out and cannot be clicked. |
| Controls | Start date, end date, indoor room, tick boxes for energy, temperature and humidity, and a **Show** button |
| Message line | Loading, error and downsampling messages |
| Charts | Energy, temperature and humidity, one below the other |
| Summary table | One row per displayed variable: min, mean, max and unit |

When the page opens, it shows the last 7 days of the dataset (2016-05-21 to 2016-05-27).
The date pickers only offer dates inside the dataset (2016-01-11 to 2016-05-27).

## Chart list
| Chart | Series | Unit | Requirement |
|---|---|---|---|
| Energy | `appliances_wh`, `lights_wh` | Wh per 10 minutes | FR-03 |
| Temperature | chosen room (`t1` to `t9`, except `t6`), outdoor `t_out` | °C | FR-04 |
| Humidity | chosen room (`rh_1` to `rh_9`, except `rh_6`), outdoor `rh_out` | % | FR-04 |

Each chart has a title, axis labels with units, a legend, and values shown on hover.

**Room names** (from the dataset description): 1 kitchen, 2 living room, 3 laundry room, 4 office, 5 bathroom, 7 ironing room, 8 teenager's room, 9 parents' room.
Sensor 6 is outside the building, so it is not offered as an indoor room.

## How the page uses the API
One request per click on **Show**:

`GET /api/measurements?start=2016-05-21T00:00:00&end=2016-05-27T23:50:00&fields=appliances_wh,lights_wh,t1,t_out,rh_1,rh_out`

- The start date becomes `00:00:00` and the end date becomes `23:50:00`, so both days are included in full.
- Only the ticked variables are requested.
- The summary table uses `summary` from the response. It is calculated from all readings, even when the charts are downsampled.

## Messages
| Case | What the user sees |
|---|---|
| A date is missing, or the start is after the end | A message next to the controls; no request is sent |
| No variable is ticked | "Choose at least one variable."; no request is sent |
| `422` from the API | The reason given by the API |
| `200` with `count` 0 | "There is no data for this period." |
| `503` from the API | "No data has been loaded yet." |
| Server cannot be reached | "The server is not responding. Try again." |
| `downsampled` is true | "Showing 5,000 of N readings. The summary uses all of them." |

After any failure the old charts are cleared, so they are not mistaken for the new period.

## Files
| File | Purpose |
|---|---|
| `src/frontend/history.html` | History page |
| `src/frontend/style.css` | Style shared by all pages |
| `src/frontend/nav.js` | Navigation bar shared by all pages |
| `src/frontend/history.js` | Controls, API request, charts and summary table |
| `src/frontend/vendor/` | Local copy of Plotly.js, so the dashboard works without internet |
| `src/backend/app/main.py` | Small addition: serve `src/frontend/`, and open History at `/` |

To add a page: create its `.html` and `.js` files, include `style.css` and `nav.js`, and mark it as available in `nav.js`.

## Test plan
System tests (`tests/system/test_history_page.py`) open the page in a real browser against a running server that uses the sample dataset.

| ID | Scenario | Expected result | Requirement |
|---|---|---|---|
| ST-01 | Open the History page | Navigation bar with six pages, History highlighted | FR-03 |
| ST-02 | Choose a date range and click Show | Three charts appear, and their first and last points are inside the range | FR-03, FR-04 |
| ST-03 | Compare the summary table with the API summary | Min, mean and max are the same after rounding | FR-04 |
| ST-04 | Change the room | The temperature and humidity charts show the new room | FR-04 |
| ST-05 | Untick humidity | The humidity chart and its table rows are not shown | FR-04 |
| ST-06 | Choose a start date after the end date | A message is shown and no request is sent | NFR-03 |
| ST-07 | The API answers 422, 503, or an empty period | The matching message is shown and the old charts are cleared | NFR-03 |
| ST-08 | A response is marked as downsampled | The downsampling message is shown | NFR-01 |

`tests/unit/test_summary_stats.py` (v0.3.0) already checks the summary calculation and downsampling.

## Done when
- At least three charts are displayed for a chosen date range.
- The summary table matches the API.
- ST-01 to ST-08 pass, and all earlier tests still pass.
