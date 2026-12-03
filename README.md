<img src="frontend/public/brand/logo.svg" alt="ProfileFinder AI" height="48">

# ProfileFinder AI

Consent-based SaaS that helps people discover and organise **their own** public social
media profiles using official platform APIs, authorised OAuth connections and public
cross-links. No facial recognition, no biometric matching, no fabricated results.

- **Frontend:** Angular (standalone components, signals), Angular Material, Tailwind CSS
- **Backend:** Python, FastAPI, SQLAlchemy, Alembic, Celery
- **Data:** PostgreSQL (RLS), Redis, AWS S3

## Quick start
```bash
cp .env.example .env            # set SECRET_KEY and ENCRYPTION_KEY
docker compose up -d --build
```
Open http://localhost:8080 (app) and http://localhost:8026 (Mailpit, for verification e-mails).
Details, security notes and the hot-reload workflow: [docs/deployment/docker.md](docs/deployment/docker.md).

## Repository layout

```
frontend/         Angular application
backend/          FastAPI app, agents, integrations, workers, migrations, tests
infrastructure/   Docker, deployment, monitoring
docs/             architecture, api, privacy, deployment, task log
```

## Status
See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) and the task log in [docs/tasks](docs/tasks/README.md).
