"""fix ledger purge trigger returning OLD on UPDATE

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03

The 0002 trigger function returned ``COALESCE(OLD, NEW)`` when a purge was allowed. For a
BEFORE UPDATE trigger, returning OLD silently discards the change, so account-deletion
redaction of the consent ledger had no effect. Return NEW for UPDATE and OLD for DELETE.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_ledger_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF COALESCE(current_setting('app.allow_ledger_purge', true), 'off') = 'on' THEN
                IF TG_OP = 'DELETE' THEN
                    RETURN OLD;
                END IF;
                RETURN NEW;
            END IF;
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
        END;
        $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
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
