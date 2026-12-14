# Frontend Contribution Scope and Safety Boundaries

## Mission
This contribution is limited to the frontend: visual design, layout, responsive behavior, accessibility, UI components, client-side interactions, and frontend tests. The backend is owned by other contributors.

**Target frontend framework:** **React** (replacing/migrating the legacy Flutter Web UI per contributor direction, while preserving all backend integration contracts and shared assets).

## Hard boundaries — do not cross
Unless the repository owner explicitly gives separate written approval:
1. **Do not modify backend code or backend behavior.**
2. Do not modify API handlers, server routes, controllers, services, middleware, database schemas, migrations, models, ORM configuration, background jobs, server-side authentication, deployment infrastructure, or backend environment configuration.
3. Do not change API request/response contracts, endpoint paths, HTTP methods, validation rules, authorization rules, or business logic.
4. Do not rename, move, delete, or reformat backend files.
5. Do not make broad automated edits, mass formatting, dependency upgrades, or lockfile changes that could affect backend dependencies.
6. Never commit `.env` files, secrets, credentials, private keys, tokens, or generated user data.
7. Do not reset, force-push, rebase, amend, or overwrite another contributor's work without explicit approval.

## Allowed work
- React frontend pages, layouts, components, hooks, styles, themes, assets, and client-side interaction code.
- Frontend-only state and presentation logic.
- Frontend tests, accessibility improvements, responsive design, and UI documentation.
- Adapting the React UI to existing backend APIs without changing those APIs.
- Configuring the React build output to `frontend/build/web` (if replacing `frontend/`) so the existing backend static file mount works without backend edits, while preserving `frontend/assets/example.png` (read by `scripts/smoke_test.py`).
- Adding frontend-only npm dependencies only when necessary, compatible with the package manager (`npm`), and approved by the project owner where required.

## API integration rules
- Inspect existing API contracts and current frontend usage before integrating.
- Treat backend contracts as read-only.
- Reuse existing API clients, types, auth flows, and error handling.
- If the required endpoint or behavior does not exist, do not create or alter backend code. Document the gap and ask the backend owner.
- Never invent mock API behavior that could be mistaken for production behavior. Clearly label temporary mocks and isolate them.

## Before editing a file
1. Identify its responsibility and ownership using `PROJECT.md` and repository evidence.
2. Confirm it is frontend-owned and not shared/backend-sensitive.
3. Check `git status` and preserve existing uncommitted work.
4. Make the smallest focused change.
5. Review the diff for accidental backend, configuration, or unrelated changes.

If ownership is unclear, **do not edit the file**. Ask the project owner.

## Git rules
- Work only on the assigned frontend branch.
- Fetch and inspect remote branches before creating a branch.
- Never assume the default branch name.
- Never overwrite an existing branch. If the requested branch exists, stop and ask whether to use it or choose another.
- Do not push unless explicitly requested.
- Keep commits focused and descriptive.
- Never commit unrelated changes belonging to another contributor.

## Validation
Run relevant frontend lint, typecheck, tests, and build commands where available. Report exact commands and outcomes. Do not modify backend code merely to make a frontend build pass; report the blocker.

## Required documentation after each task
- Append an entry to `CHANGELOG.md`.
- Update `PROJECT.md` if file responsibilities, UI architecture, routes, components, commands, or verified data flows changed.
- Record backend/API gaps without changing backend implementation.
- Include validation results and any follow-up work.

## Stop conditions
Stop and ask the project owner if:
- A requested UI change requires backend/API/schema/auth changes.
- A needed file is shared or its ownership is unclear.
- The working tree contains unexplained changes.
- The requested branch already exists or branch history is unclear.
- A command would delete, overwrite, reset, migrate, or otherwise risk shared work.
