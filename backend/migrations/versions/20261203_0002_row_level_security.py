"""row level security, immutable ledgers and app-role grants

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03

* Every tenant table gets RLS (FORCE'd so even the table owner is subject to it) with a
  policy keyed on the transaction-local setting ``app.current_user_id``. Trusted
  server-side operations set ``app.rls_bypass = on`` for their transaction only.
* ``consent_records`` and ``audit_logs`` are append-only: UPDATE/DELETE raise unless the
  data-deletion workflow sets ``app.allow_ledger_purge = on``.
* If the restricted runtime role ``profilefinder_app`` exists (created by
  infrastructure/docker/postgres/init-app-role.sh), it is granted DML on all tables.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# table -> column holding the owning user id
TENANT_TABLES: dict[str, str] = {
    "users": "id",
    "user_sessions": "user_id",
    "consent_records": "user_id",
    "uploads": "user_id",
    "discovery_jobs": "user_id",
    "job_events": "user_id",
    "connected_accounts": "user_id",
    "discovered_profiles": "user_id",
    "profile_evidence": "user_id",
    "reports": "user_id",
    "subscriptions": "user_id",
    "deletion_requests": "user_id",
}

IMMUTABLE_TABLES = ("consent_records", "audit_logs")


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app_current_user_id() RETURNS uuid
        LANGUAGE sql STABLE AS $$
            SELECT NULLIF(current_setting('app.current_user_id', true), '')::uuid
        $$;

        CREATE OR REPLACE FUNCTION app_rls_bypass() RETURNS boolean
        LANGUAGE sql STABLE AS $$
            SELECT COALESCE(current_setting('app.rls_bypass', true), 'off') = 'on'
        $$;

        CREATE OR REPLACE FUNCTION prevent_ledger_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF COALESCE(current_setting('app.allow_ledger_purge', true), 'off') = 'on' THEN
                RETURN COALESCE(OLD, NEW);
            END IF;
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
        END;
        $$;
        """
    )

    for table, column in TENANT_TABLES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
                USING (app_rls_bypass() OR {column} = app_current_user_id())
                WITH CHECK (app_rls_bypass() OR {column} = app_current_user_id())
            """
        )

    # Audit logs: anyone may append; reading is limited to the subject or system context.
    op.execute("ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY audit_insert ON audit_logs FOR INSERT WITH CHECK (true)")
    op.execute(
        "CREATE POLICY audit_select ON audit_logs FOR SELECT "
        "USING (app_rls_bypass() OR subject_user_id = app_current_user_id())"
    )
    op.execute(
        "CREATE POLICY audit_purge ON audit_logs FOR DELETE USING (app_rls_bypass())"
    )

    for table in IMMUTABLE_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER {table}_immutable
                BEFORE UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION prevent_ledger_mutation()
            """
        )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'profilefinder_app') THEN
                GRANT USAGE ON SCHEMA public TO profilefinder_app;
                GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO profilefinder_app;
                GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO profilefinder_app;
                GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO profilefinder_app;
                REVOKE UPDATE, DELETE ON alembic_version FROM profilefinder_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    for table in IMMUTABLE_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS {table}_immutable ON {table}")
    for name in ("audit_insert", "audit_select", "audit_purge"):
        op.execute(f"DROP POLICY IF EXISTS {name} ON audit_logs")
    op.execute("ALTER TABLE audit_logs NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE audit_logs DISABLE ROW LEVEL SECURITY")
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION IF EXISTS prevent_ledger_mutation()")
    op.execute("DROP FUNCTION IF EXISTS app_rls_bypass()")
    op.execute("DROP FUNCTION IF EXISTS app_current_user_id()")
