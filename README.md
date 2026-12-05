# RoadRisk Lakehouse

A geographic and contextual road-risk data product built from France's official records of injury
accidents recorded by police and gendarmerie. These are not insurance claims, and this is not a
pricing model.

Built so far: ingestion and the bronze layer. Silver, gold, orchestration, the model and serving are
not built yet (see `docs/PLAN.md`).

## Run

```bash
uv sync
uv run roadrisk download   # or: uv run roadrisk import-drop <data-drop checkout>/data
uv run roadrisk bronze
```

Requires Java 21. `download` has been tested against a mocked API only.

## Measured on 2026-12-05 (2 CPUs, 7.8 GB RAM, `local[*]`)

| Measure | Value | Command |
|---|---|---|
| Bronze rows, 84 files, 2005-2025 | 8,033,539 | `uv run python scripts/verify_bronze.py` |
| `caracteristiques` / `lieux` | 1,341,190 / 1,389,097 | same |
| `vehicules` / `usagers` | 2,289,523 / 3,013,729 | same |
| Files whose count differs from the independent count | 0 | same |
| Rerun with nothing new: rows written, load time | 0, 85.5 s | `uv run roadrisk bronze` |

Source: ONISR accident databases on data.gouv.fr, Licence Ouverte. See `NOTICE`.
