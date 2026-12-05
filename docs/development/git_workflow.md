# BrightEyes — Git Development Workflow

This workflow is aligned with BE-SOP-001, Version 1.1 (Draft for approval). It describes practical Git procedures and does not override the development standard.

## 1. Branching

Use one feature branch per Change Work Item (CWI).

Branch naming:

`feature/CWI-XXX-short-description`

Example:

`feature/CWI-006A-engineering-work-item-register`

Rules:
- Start from updated `main`.
- Never develop directly on `main`.
- Keep unrelated changes out of the feature branch.
- Keep `main` stable.

## 2. Development and Commits

Develop incrementally and commit after each tested logical milestone.

Commit naming:

`type(scope): description [CWI-ID]`

Examples:

`feat(ingestion): add file status handling [CWI-005A]`

`test(ingestion): add attendance validation tests [CWI-005B]`

Before committing:
- Run relevant tests.
- Review `git diff`.
- Check `git status`.
- Exclude unrelated files and secrets.

A CWI may contain multiple commits.

## 3. Push and Integration

After local verification:

1. Push the feature branch to GitHub.
2. Create a pull request against `main`.
3. Review the changes and resolve relevant feedback.
4. Merge after acceptance criteria are satisfied.
5. Synchronize local `main` with the integrated changes.
6. Update the CWI status.

Do not claim a push, review or merge succeeded without evidence.

## 4. Completion

A CWI is complete only when the applicable BE-SOP-001 Definition of Done is satisfied.

Git commits and pull requests preserve implementation history. Update project documentation only when meaningful information changes.
