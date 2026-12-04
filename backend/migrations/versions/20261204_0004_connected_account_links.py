"""connected_accounts.links: outbound links published on a connected account

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-04

Links an account owner publishes on their own verified account (for example in a YouTube
channel description). The Cross-Link Agent turns links to other platforms into
``verified_account_link`` evidence.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "connected_accounts",
        sa.Column(
            "links",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("connected_accounts", "links")
