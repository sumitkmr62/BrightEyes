# BrightEyes — Work-Item Register

## 1. Work-Item Status

| CWI | Description | Status | Evidence |
|---|---|---|---|
| CWI-005A | Ingestion metadata and BLOCKED file status | Integrated | PR #1 |
| CWI-005B | Attendance and targets source validation | Integrated | PR #2 |
| CWI-005C | Remove hardcoded source paths | Proposed; not approved | — |
| CWI-006A | Essential development documentation | Integrated | PR #3 and PR #5 |
| CWI-007A | Basic CSV source ingestion orchestration | In progress | Current feature branch |

## 2. Historical References

- **CWI-005A:** Commits `f413d4b`, `0863768`; merge `1b33682`.
- **CWI-005B:** Commit `fde2b41`; merge `59d7272`.
- **CWI-006A:** PR #3, merge `edc1c1070e79cbafbe8edd165b0edea5a1f3181c`; PR #5, merge `004b998`.

## 3. Current Work

**CWI-007A — Implement basic CSV source ingestion orchestration**

Branch: `feature/CWI-007A-source-ingestion-orchestration`

Scope:
- Discover the five expected CSV source files.
- Record missing files and validate available files.
- Process datasets according to their dependencies.
- Register file-level ingestion results.
- Complete the ingestion run and persist metadata.
- Handle validation failures, blocked dependencies and unexpected exceptions.

Exclusions:
- SQL Server integration.
- Spark and PySpark processing.
- Airflow orchestration.
- Incentive calculation logic.
- `pytest.ini` integration; handled separately.

Verification evidence:
- Orchestrator unit tests: 30 passed.
- Complete test suite: 70 passed in 1.78 seconds.

Delivery:
- Implementation and testing verified.
- Git review, commit, push and PR integration pending.

Detailed progress, acceptance criteria and closure evidence are maintained in `docs/development/work_units/CWI-007A.md`.