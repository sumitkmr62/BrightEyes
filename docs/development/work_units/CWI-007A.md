# CWI-007A — Basic CSV Source Ingestion Orchestration

**Status:** In progress
**Branch:** `feature/CWI-007A-source-ingestion-orchestration`

## Objective

Orchestrate CSV source discovery, validation, dependency management and ingestion metadata using the existing BrightEyes ingestion components.

## Acceptance Criteria

- [x] Discover and process all expected source files.
- [x] Enforce dataset dependencies.
- [x] Assign `FAILED` and `BLOCKED` statuses correctly.
- [x] Make valid upstream reference IDs available to dependent datasets.
- [x] Prevent duplicate ingestion results.
- [x] Complete the ingestion-run lifecycle and persist metadata.

## Approved Dataset Dependencies

| Dataset | Depends on |
|---|---|
| Stores | None |
| Employees | Stores |
| Sales | Stores and Employees |
| Attendance | Employees |
| Targets | Employees |

## Development Progress

- [x] Basic source discovery.
- [x] Missing-file handling and result registration.
- [x] Validation-result registration.
- [x] Individual source-file validation.
- [x] Stores validation and valid store ID loading.
- [x] Employee validation and employee ID loading.
- [x] Sales dependency-aware processing.
- [x] Attendance dependency-aware processing.
- [x] Targets dependency-aware processing.
- [x] Correct `BLOCKED` handling.
- [x] Duplicate-result prevention.
- [x] Ingestion lifecycle and metadata persistence.

## Quality Verification

- [x] Relevant unit tests — PASS.
- [x] Dependency and failure scenarios — PASS.
- [x] Regression tests — PASS.
- [x] Complete test suite — PASS, 70 tests.
- [ ] Code and Git diff reviewed.
- [ ] Developer self-verification completed.

## Delivery Evidence

| Evidence | Reference / result |
|---|---|
| Targeted orchestrator tests | 30 passed |
| Full test execution | 70 passed in 1.78 seconds |
| Commit | Pending |
| Pull request | Pending |
| Merge into `main` | Pending |

## Outstanding Items

- Review implementation and Git diff.
- Verify documentation relocation and unrelated file changes.
- Complete developer self-verification.
- Commit, push, review and merge according to BE-SOP-001.

## Closure

**Developer self-verification:** Pending
**Engineering review:** Pending
**Integration into `main`:** Pending
**Final status:** In progress

CWI-007A may be marked **Completed** only when all acceptance criteria are satisfied, required tests pass, evidence is recorded, changes are integrated according to BE-SOP-001, and engineering acceptance is confirmed.