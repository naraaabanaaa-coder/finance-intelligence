"""Tabel transfer antar-kantong dan tarik tunai (account_transfers)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Naik ke revisi 0005."""
    op.create_table(
        "account_transfers",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.String(length=40), nullable=False),
        sa.Column("from_account_id", sa.String(length=40), nullable=False),
        sa.Column("to_account_id", sa.String(length=40), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("transfer_type", sa.String(length=20), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["from_account_id"],
            ["accounts.id"],
            name=op.f("fk_account_transfers_from_account_id_accounts"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_account_id"],
            ["accounts.id"],
            name=op.f("fk_account_transfers_to_account_id_accounts"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_account_transfers_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account_transfers")),
    )
    op.create_index(
        op.f("ix_account_transfers_user_id"),
        "account_transfers",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_account_transfers_user_id_occurred_at",
        "account_transfers",
        ["user_id", "occurred_at"],
        unique=False,
    )
    op.create_index(
        "ix_account_transfers_user_id_from_account_id",
        "account_transfers",
        ["user_id", "from_account_id"],
        unique=False,
    )
    op.create_index(
        "ix_account_transfers_user_id_to_account_id",
        "account_transfers",
        ["user_id", "to_account_id"],
        unique=False,
    )


def downgrade() -> None:
    """Turun dari revisi 0005."""
    op.drop_index(
        "ix_account_transfers_user_id_to_account_id",
        table_name="account_transfers",
    )
    op.drop_index(
        "ix_account_transfers_user_id_from_account_id",
        table_name="account_transfers",
    )
    op.drop_index(
        "ix_account_transfers_user_id_occurred_at",
        table_name="account_transfers",
    )
    op.drop_index(
        op.f("ix_account_transfers_user_id"),
        table_name="account_transfers",
    )
    op.drop_table("account_transfers")
