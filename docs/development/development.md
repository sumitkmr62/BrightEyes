# BrightEyes — Software Development SOP

**Document ID:** BE-SOP-001  
**Version:** 1.1
**Status:** Approved  
**Applies to:** All BrightEyes development activities

## 1. Purpose

Establish a practical engineering process for developing, testing, reviewing and integrating BrightEyes components.

**Primary principle:** Prioritise working software. Keep planning, documentation and maintenance proportional to the complexity of the work.

## 2. Change Work Items (CWI)

Every meaningful implementation task must have a unique Change Work Item (CWI) identifier.

Examples:
- CWI-005A: Add BLOCKED file status.
- CWI-005B: Add attendance and targets source validation.
- CWI-005C: Remove hardcoded source paths (proposed).

Each CWI should define:
- Business objective and scope.
- Acceptance criteria.
- Relevant technical approach.
- Required tests.

Keep work items focused on meaningful engineering deliverables. Do not create separate tasks for routine administration.

## 3. Development Lifecycle

Each CWI follows these stages as applicable:

1. Understand the business problem.
2. Design the simplest suitable solution.
3. Implement incrementally.
4. Test expected behaviour and relevant failure cases.
5. Review correctness and unintended changes.
6. Commit, push, review and merge.
7. Update essential documentation and close the CWI.

Avoid unnecessary planning and repeated verification.

## 4. Code Development and Learning

For meaningful implementation work, follow these five principles:

1. **Business Logic & Problem:** Understand the requirement.
2. **Mental Model:** Understand the data flow and transformation.
3. **Code Implementation:** Write clean, maintainable code.
4. **Under-the-Hood Execution:** Understand important execution details.
5. **Industry Context:** Understand relevant production practices.

Develop one logical responsibility at a time. Explanations should be proportional to the complexity of the implementation.

Completing a component does not automatically close its CWI.

## 5. Testing Standards

- Use pytest for Python unit testing.
- Preserve existing tests unless a deliberate change is required.
- Add regression tests when behaviour changes.
- Test normal, invalid and relevant boundary conditions.
- Run the applicable complete test suite before integration.
- Investigate failures rather than weakening tests.
- Never claim a test passed without executing it.

## 6. Git Branching and Commits

Use one feature branch per CWI, created from updated `main`.

Branch convention:

`feature/CWI-XXX-short-description`

Commit convention:

`type(scope): description [CWI-ID]`

Rules:
- Keep `main` stable.
- Never develop directly on `main`.
- Keep unrelated changes out of feature branches.
- Commit after tested logical milestones.
- Review `git diff` and `git status` before committing.
- Exclude unrelated and sensitive files.
- Push feature branches and use pull requests for integration.

See `git_workflow.md` for practical Git procedures.

## 7. Definition of Done

A CWI is complete when:
- Business requirements and acceptance criteria are satisfied.
- Implementation and relevant tests are reviewed.
- No unintended changes remain.
- Changes are committed and pushed.
- Changes are merged into `main`.
- Necessary documentation is updated.

## 8. Work Status

| Status | Meaning |
|---|---|
| Planned | Requirements identified |
| Designed | Technical approach established |
| Implemented | Code written |
| Verified | Required tests and reviews passed |
| Committed | Changes recorded in Git |
| Pushed | Changes synchronized with GitHub |
| Integrated | Changes merged into `main` |
| Completed | Applicable Definition of Done satisfied |

Do not use these statuses interchangeably.

## 9. Documentation

Maintain only documentation that supports development, maintenance or business understanding.

Current structure:

```text
docs/
├── work_units/
│   ├── architecture.md
│   ├── business-requirements.md
│   ├── business-rules.md
│   ├── data-dictionary.md
│   └── source-data-contracts.md
└── development/
    ├── development.md
    ├── git_workflow.md
    ├── work-items.md
    └── work_units/
        └── CWI-007A.md
```

Git history and pull requests preserve implementation history. Documentation should capture important business rules, technical decisions and information not readily understood from the code.

The work-item register provides a concise overview of CWI status and evidence. Individual CWI records maintain task-specific acceptance criteria, progress and closure evidence.

Avoid duplication and unnecessary documentation.

## 10. Development Environment

- Operating system: Windows.
- Shell: PowerShell.
- Python: 3.11.9.
- Virtual environment: `.venv`.
- Test framework: pytest.
- Repository: GitHub BrightEyes.

## 11. Engineering Principles

1. No implementation without a defined requirement.
2. Prefer simple solutions over unnecessary abstractions.
3. No large, unexplained code dumps.
4. Test meaningful behaviour changes.
5. No unrelated changes within a CWI.
6. No direct development on `main`.
7. No completion claims without verification.
8. Preserve backward compatibility unless a change is approved.
9. Protect data integrity and lineage.
10. Build for current requirements; extend when real needs arise.