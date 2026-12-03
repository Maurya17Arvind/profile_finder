# Task 00 — Project structure & architecture

- **Branch:** `chore/project-structure`
- **Phase:** 1 — Foundation

## Goal
Create the repository layout and the architecture documentation that later tasks build on.

## Delivered
- Monorepo layout: `frontend/`, `backend/`, `infrastructure/`, `docs/`.
- `docs/architecture/overview.md` — layers, key decisions, privacy invariants.
- `DEVELOPMENT_STATUS.md` — living status file (completed / pending / known issues / external approvals).
- `.gitignore` covering Python, Node/Angular and secrets.

## Git workflow
- `develop` is the integration branch.
- Each task: `git checkout -b <type>/<name> develop` → implement → test → push branch →
  `git merge --no-ff` into `develop` → push `develop`.
