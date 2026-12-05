# Plan

Status on 2026-12-05: milestones 1 and 2 are built; population coverage is still incomplete.

Data reaches the build workspace through the `data-drop` branch. Docker and OpenTofu are unavailable there.

| # | Milestone | Exit evidence |
|---|---|---|
| 1 | Data discovery and verification | Manifest with checksums; real headers compared with the documentation for every year |
| 2 | Ingestion and bronze | Row counts per file; a rerun adds no batch |
| 3 | Silver with quarantine | Reconciliation: bronze = silver + quarantined + superseded |
| 4 | Gold and contracts | Contract tests pass |
| 5 | Orchestration and checks | Dagster run; alert received by a mock webhook |
| 6 | Idempotency and recovery | Identical content hashes after a killed and repeated run |
| 7 | ML | Time-based split; metrics logged in MLflow |
| 8 | Serving and MCP | API and injection tests pass |
| 9 | CI, Docker, IaC | Green run from a clean clone; image builds; validation output |
| 10 | Documentation, benchmarks, interview guide | Every number traced to a command |
