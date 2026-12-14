# Instructions for AI coding agents

Read `FRONTEND_SCOPE.md`, `PROJECT.md`, and `CHANGELOG.md` before making changes.

## Role
You are assisting a contributor responsible only for the frontend. Your job is to understand the existing repository, create or improve the frontend UI in **React**, and document your work. Backend implementation belongs to other contributors.

## Mandatory workflow
1. Inspect repository status, remotes, branches, and project instructions before acting.
2. Preserve all existing user and teammate changes.
3. Audit the repository before editing. Do not claim to have inspected files you did not inspect.
4. Build an accurate `PROJECT.md` from actual source code and configuration.
5. Use `FRONTEND_SCOPE.md` as a hard allowlist / denylist.
6. Make only focused frontend changes.
7. Review `git diff` and confirm backend-owned files are unchanged.
8. Run available frontend checks.
9. Append a detailed entry to `CHANGELOG.md`.
10. Update `PROJECT.md` when architecture or file responsibilities change.

## Changelog discipline
Every meaningful task must be recorded. Include date/time with timezone, branch, summary, exact changed paths, impact, validation commands/results, and follow-ups. Append a new entry at the top of the history; never erase previous entries. If no code changed, record the audit/setup activity accurately.

## Accuracy and safety
- Never fabricate file purposes, commands, API contracts, or test results.
- Never expose secrets in documentation or terminal output.
- Do not modify backend, database, API contract, auth, deployment, or shared business logic.
- Do not perform destructive Git operations.
- If a requirement cannot be met within frontend scope, stop and explain the dependency instead of crossing the boundary.
- Ask before pushing, opening a PR, changing branch strategy, or modifying ambiguous shared files.

## Completion report
At the end of each task, report:
- What changed
- Files touched
- Confirmation that backend files were not changed
- Tests / checks and actual results
- Changelog entry added
- Remaining risks or blockers
