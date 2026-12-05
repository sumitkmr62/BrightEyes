# BrightEyes — Work-Item Register

| CWI | Description | Status | Evidence |
|---|---|---|---|
| CWI-005A | Ingestion metadata and BLOCKED file status | Integrated | PR #1 |
| CWI-005B | Attendance and targets source validation | Integrated | PR #2 |
| CWI-005C | Remove hardcoded source paths | Proposed; not approved | — |
| CWI-006A | Essential development documentation | In progress | Current feature branch |

## Historical References

- CWI-005A: Commits `f413d4b`, `0863768`; merge `1b33682`.
- CWI-005B: Commit `fde2b41`; merge `59d7272`.

## Current Work

**CWI-006A:** Establish and correct essential development documentation.

Branch: `feature/CWI-006A-engineering-work-item-register`

Scope:
- Maintain this compact work-item register.
- Correct BE-SOP-001.
- Align Git workflow documentation with BE-SOP-001.

Exclusions:
- Application-code changes.
- CWI-005C implementation.
- `pytest.ini` integration; handled separately.

**Completion criteria:** Documentation reviewed, changes committed, pushed and merged into `main`.

Update this register when a CWI's status changes. Detailed implementation history belongs in Git and pull requests.
