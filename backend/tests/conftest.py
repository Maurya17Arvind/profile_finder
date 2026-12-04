"""Test configuration.

Unit/API tests run against a throw-away SQLite database so they need no infrastructure.
PostgreSQL-specific behaviour (RLS, immutable ledgers) is tested in ``test_postgres_*.py``
against a real database when ``PG_TEST_OWNER_URL`` and ``PG_TEST_APP_URL`` are set.
"""

import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="pf-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["ENVIRONMENT"] = "test"
os.environ["EMAIL_BACKEND"] = "memory"
os.environ["COOKIE_SECURE"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-123456"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["LOCAL_STORAGE_PATH"] = (_tmp / "storage").as_posix()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_db():
    from app.core import once
    from app.core.rate_limit import get_limiter
    from app.integrations import health
    from app.services import email as mailer

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    mailer.outbox.clear()
    get_limiter().reset()
    once.reset()
    health.reset()
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    with TestClient(app, base_url="http://testserver") as c:
        yield c
