"""Perluasan akun (kantong) dan tabel rencana bulanan beserta realisasinya.

Perubahan:
- Menambah kolom opsional ``icon``, ``color``, dan ``description`` ke ``accounts``
  agar setiap akun/kantong bisa diberi identitas visual dan catatan.
- Membuat tabel ``monthly_plans``, ``monthly_plan_items``, dan
  ``monthly_plan_realizations`` untuk perencanaan keuangan satu bulan dan
  pencatatan realisasi uang masuk/keluar yang terpisah dari ``transactions``.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# pengenal revisi, dipakai oleh Alembic
revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Naik ke revisi 0004."""
    with op.batch_alter_table("accounts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("icon", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("color", sa.String(length=9), nullable=True))
        batch_op.add_column(sa.Column("description", sa.String(length=255), nullable=True))

    op.create_table(
        "monthly_plans",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.String(length=40), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_monthly_plans_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_monthly_plans")),
        sa.UniqueConstraint("user_id", "year", "month", name="uq_monthly_plans_user_year_month"),
    )
    op.create_index(op.f("ix_monthly_plans_user_id"), "monthly_plans", ["user_id"], unique=False)
    op.create_index(
        "ix_monthly_plans_user_year_month",
        "monthly_plans",
        ["user_id", "year", "month"],
        unique=False,
    )

    op.create_table(
        "monthly_plan_items",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("plan_id", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.String(length=40), nullable=False),
        sa.Column("account_id", sa.String(length=40), nullable=False),
        sa.Column("category_id", sa.String(length=40), nullable=True),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("planned_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_monthly_plan_items_account_id_accounts"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_monthly_plan_items_category_id_categories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["monthly_plans.id"],
            name=op.f("fk_monthly_plan_items_plan_id_monthly_plans"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_monthly_plan_items_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_monthly_plan_items")),
    )
    op.create_index(
        op.f("ix_monthly_plan_items_plan_id"), "monthly_plan_items", ["plan_id"], unique=False
    )
    op.create_index(
        op.f("ix_monthly_plan_items_user_id"), "monthly_plan_items", ["user_id"], unique=False
    )
    op.create_index(
        "ix_monthly_plan_items_plan_id_type",
        "monthly_plan_items",
        ["plan_id", "type"],
        unique=False,
    )
    op.create_index(
        "ix_monthly_plan_items_user_id_account_id",
        "monthly_plan_items",
        ["user_id", "account_id"],
        unique=False,
    )

    op.create_table(
        "monthly_plan_realizations",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("plan_id", sa.String(length=40), nullable=False),
        sa.Column("plan_item_id", sa.String(length=40), nullable=True),
        sa.Column("user_id", sa.String(length=40), nullable=False),
        sa.Column("account_id", sa.String(length=40), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_monthly_plan_realizations_account_id_accounts"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["monthly_plans.id"],
            name=op.f("fk_monthly_plan_realizations_plan_id_monthly_plans"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_item_id"],
            ["monthly_plan_items.id"],
            name=op.f("fk_monthly_plan_realizations_plan_item_id_monthly_plan_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_monthly_plan_realizations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_monthly_plan_realizations")),
    )
    op.create_index(
        op.f("ix_monthly_plan_realizations_plan_id"),
        "monthly_plan_realizations",
        ["plan_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_monthly_plan_realizations_plan_item_id"),
        "monthly_plan_realizations",
        ["plan_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_monthly_plan_realizations_user_id"),
        "monthly_plan_realizations",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_monthly_plan_realizations_plan_id_type",
        "monthly_plan_realizations",
        ["plan_id", "type"],
        unique=False,
    )
    op.create_index(
        "ix_monthly_plan_realizations_plan_id_occurred_on",
        "monthly_plan_realizations",
        ["plan_id", "occurred_on"],
        unique=False,
    )
    op.create_index(
        "ix_monthly_plan_realizations_user_id_account_id",
        "monthly_plan_realizations",
        ["user_id", "account_id"],
        unique=False,
    )


def downgrade() -> None:
    """Turun dari revisi 0004."""
    op.drop_index(
        "ix_monthly_plan_realizations_user_id_account_id",
        table_name="monthly_plan_realizations",
    )
    op.drop_index(
        "ix_monthly_plan_realizations_plan_id_occurred_on",
        table_name="monthly_plan_realizations",
    )
    op.drop_index(
        "ix_monthly_plan_realizations_plan_id_type",
        table_name="monthly_plan_realizations",
    )
    op.drop_index(
        op.f("ix_monthly_plan_realizations_user_id"),
        table_name="monthly_plan_realizations",
    )
    op.drop_index(
        op.f("ix_monthly_plan_realizations_plan_item_id"),
        table_name="monthly_plan_realizations",
    )
    op.drop_index(
        op.f("ix_monthly_plan_realizations_plan_id"),
        table_name="monthly_plan_realizations",
    )
    op.drop_table("monthly_plan_realizations")

    op.drop_index(
        "ix_monthly_plan_items_user_id_account_id",
        table_name="monthly_plan_items",
    )
    op.drop_index(
        "ix_monthly_plan_items_plan_id_type",
        table_name="monthly_plan_items",
    )
    op.drop_index(
        op.f("ix_monthly_plan_items_user_id"),
        table_name="monthly_plan_items",
    )
    op.drop_index(
        op.f("ix_monthly_plan_items_plan_id"),
        table_name="monthly_plan_items",
    )
    op.drop_table("monthly_plan_items")

    op.drop_index("ix_monthly_plans_user_year_month", table_name="monthly_plans")
    op.drop_index(op.f("ix_monthly_plans_user_id"), table_name="monthly_plans")
    op.drop_table("monthly_plans")

    with op.batch_alter_table("accounts", schema=None) as batch_op:
        batch_op.drop_column("description")
        batch_op.drop_column("color")
        batch_op.drop_column("icon")
