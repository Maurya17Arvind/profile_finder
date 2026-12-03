"""Database engine, session factory and tenant (RLS) context helpers."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _make_engine(url: str) -> Engine:
    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


engine = _make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _apply_rls_settings(session: Session, connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    tenant = session.info.get("tenant_id")
    bypass = session.info.get("rls_bypass", False)
    connection.execute(
        text(
            "SELECT set_config('app.current_user_id', :uid, true),"
            " set_config('app.rls_bypass', :bypass, true)"
        ),
        {"uid": str(tenant) if tenant else "", "bypass": "on" if bypass else "off"},
    )


@event.listens_for(Session, "after_begin")
def _on_transaction_begin(session: Session, transaction, connection) -> None:  # noqa: ARG001
    # Transaction-local settings vanish at COMMIT, so re-apply them on every new
    # transaction. They can therefore never leak across pooled connections.
    _apply_rls_settings(session, connection)


def set_tenant(db: Session, user_id: uuid.UUID | None) -> None:
    """Scope the session to a tenant for PostgreSQL Row-Level Security."""
    db.info["tenant_id"] = user_id
    if db.in_transaction():
        _apply_rls_settings(db, db.connection())


def set_system_context(db: Session, enabled: bool = True) -> None:
    """Allow a trusted server-side operation (login lookup, workers, admin aggregates)
    to bypass RLS. Use sparingly and never with user-controlled input deciding scope."""
    db.info["rls_bypass"] = enabled
    if db.in_transaction():
        _apply_rls_settings(db, db.connection())


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def system_session() -> Iterator[Session]:
    """Session for background/system work with RLS bypass enabled."""
    db = SessionLocal()
    try:
        set_system_context(db)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
