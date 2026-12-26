# v0.2.0 Data ingestion design

Requirement: FR-01. Related: SD-01, `uml/data/erd.mmd`, `uml/class/class_ingestion.mmd`.
Data flow: `uml/data/dataflow_ingestion.mmd`.

## Validation rules
Any failure rejects the whole file and writes nothing.

1. Exactly the 29 expected columns.
2. At least one data row.
3. Timestamps in `YYYY-MM-DD HH:MM:SS` format, with no duplicates.
4. Every kept value is present, numeric and finite.
5. `Appliances` and `lights` are whole numbers.

`rv1` and `rv2` are dropped. Re-running inserts only timestamps not already stored.

## Test plan
| Test | Type |
|---|---|
| Valid sample; bad values, columns, duplicates, empty file | Unit |
| Load, re-run, partial load, bad file, zip extraction | Integration |
| Full dataset: 19,735 rows, then 0 on re-run | Manual check |

## Diagrams

![Data flow](../uml/rendered/dataflow_ingestion.png)

![Ingestion classes](../uml/rendered/class_ingestion.png)
