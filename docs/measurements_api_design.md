# v0.3.0 Measurements API design

Requirements: FR-02, FR-04, NFR-01, NFR-03. Related: SD-02. Component view: `uml/c4/c4_component.mmd`.


## Endpoints
`start` and `end` are inclusive ISO 8601 timestamps without a time zone.

| Endpoint | Returns |
|---|---|
| `GET /api/measurements?start&end&fields` | `{count, downsampled, points[], summary{}}` |
| `GET /api/measurements/summary?start&end&fields` | `{count, summary{field: {min, mean, max}}}` |

`fields` is a comma-separated list of column names (default: all). `Appliances` and `lights` are accepted as aliases.
`count` is the number of rows before downsampling, and the summary uses all of them.
Above 5,000 rows, evenly spaced points are returned, keeping the first and last.

## Errors
| Code | Case |
|---|---|
| 422 | Missing or unparseable date, time zone given, `start` not before `end`, range outside the dataset, unknown field |
| 503 | No data has been loaded |

## Test plan
Unit: summaries, downsampling. Integration: exact rows for a range, fields, error codes, one month under 2 s.
