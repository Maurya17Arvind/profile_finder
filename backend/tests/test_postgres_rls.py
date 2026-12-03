"""PostgreSQL Row-Level Security and immutable-ledger tests.

Requires a migrated database and two URLs:
  PG_TEST_OWNER_URL  schema owner (used only to clean up)
  PG_TEST_APP_URL    restricted ``profilefinder_app`` role (subject to RLS)
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.database import set_system_context, set_tenant
from app.models import ConsentRecord, DiscoveryJob, User
from app.models.enums import ConsentAction, ConsentType

OWNER_URL = os.getenv("PG_TEST_OWNER_URL")
APP_URL = os.getenv("PG_TEST_APP_URL")

pytestmark = pytest.mark.skipif(not (OWNER_URL and APP_URL), reason="PostgreSQL test URLs not configured")


@pytest.fixture(autouse=True)
def _reset_db():  # override the SQLite reset fixture from conftest
    yield


@pytest.fixture
def app_engine():
    eng = create_engine(APP_URL)
    yield eng
    eng.dispose()


@pytest.fixture
def two_tenants(app_engine):
    """Create two users, each with a consent grant and a discovery job."""
    ids = []
    with Session(app_engine) as db:
        set_system_context(db)
        for n in range(2):
            u = User(email=f"rls-{uuid.uuid4().hex}@example.com", full_name=f"T{n}", password_hash="x")
            db.add(u)
            db.flush()
            c = ConsentRecord(
                user_id=u.id,
                consent_type=ConsentType.DISCOVERY,
                action=ConsentAction.GRANTED,
                policy_version="v1",
                statement="ok",
            )
            db.add(c)
            db.flush()
            db.add(DiscoveryJob(user_id=u.id, consent_id=c.id, subject_name=f"T{n}"))
            ids.append(u.id)
        db.commit()
    yield ids
    owner = create_engine(OWNER_URL)
    with owner.begin() as conn:
        conn.execute(text("SET LOCAL app.allow_ledger_purge = 'on'"))
        for table in ("discovery_jobs", "consent_records", "users"):
            col = "id" if table == "users" else "user_id"
            conn.execute(text(f"DELETE FROM {table} WHERE {col} = ANY(:ids)"), {"ids": ids})
    owner.dispose()


def test_tenant_sees_only_own_rows(app_engine, two_tenants):
    a, b = two_tenants
    with Session(app_engine) as db:
        set_tenant(db, a)
        jobs = db.query(DiscoveryJob).all()
        assert {j.user_id for j in jobs} == {a}
        # Even an explicit filter for another tenant returns nothing.
        assert db.query(DiscoveryJob).filter(DiscoveryJob.user_id == b).count() == 0
        assert db.get(User, b) is None


def test_no_tenant_context_sees_nothing(app_engine, two_tenants):
    with Session(app_engine) as db:
        assert db.query(DiscoveryJob).count() == 0
        assert db.query(User).count() == 0


def test_tenant_context_survives_commit(app_engine, two_tenants):
    a, _ = two_tenants
    with Session(app_engine) as db:
        set_tenant(db, a)
        assert db.query(DiscoveryJob).count() == 1
        db.commit()
        assert db.query(DiscoveryJob).count() == 1


def test_cannot_insert_rows_for_another_tenant(app_engine, two_tenants):
    a, b = two_tenants
    with Session(app_engine) as db:
        set_tenant(db, a)
        db.add(
            ConsentRecord(
                user_id=b,
                consent_type=ConsentType.TERMS,
                action=ConsentAction.GRANTED,
                policy_version="v1",
                statement="forged",
            )
        )
        with pytest.raises(DBAPIError, match="row-level security"):
            db.flush()


def test_consent_ledger_is_append_only(app_engine, two_tenants):
    a, _ = two_tenants
    with Session(app_engine) as db:
        set_tenant(db, a)
        rec = db.query(ConsentRecord).filter_by(user_id=a).first()
        rec.statement = "tampered"
        with pytest.raises(DBAPIError, match="append-only"):
            db.flush()
        db.rollback()
        set_tenant(db, a)
        rec = db.query(ConsentRecord).filter_by(user_id=a).first()
        db.delete(rec)
        with pytest.raises(DBAPIError, match="append-only"):
            db.flush()
