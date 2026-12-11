"""Create the initial user and preference tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-11

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "display_name",
            sa.String(length=120),
            server_default=sa.text("'Local user'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_table(
        "user_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "meal_budget_paise",
            sa.Integer(),
            server_default="30000",
            nullable=False,
        ),
        sa.Column(
            "daily_calorie_target",
            sa.Integer(),
            server_default="2000",
            nullable=False,
        ),
        sa.Column(
            "protein_target_g",
            sa.Integer(),
            server_default="60",
            nullable=False,
        ),
        sa.Column(
            "diet_type",
            sa.String(length=20),
            server_default=sa.text("'any'"),
            nullable=False,
        ),
        sa.Column("allergens", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "daily_calorie_target >= 0",
            name=op.f("ck_user_preferences_calorie_target_non_negative"),
        ),
        sa.CheckConstraint(
            "diet_type IN ('any', 'vegetarian', 'vegan', 'eggetarian')",
            name=op.f("ck_user_preferences_diet_type_valid"),
        ),
        sa.CheckConstraint(
            "meal_budget_paise >= 0",
            name=op.f("ck_user_preferences_meal_budget_non_negative"),
        ),
        sa.CheckConstraint(
            "protein_target_g >= 0",
            name=op.f("ck_user_preferences_protein_target_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_preferences_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_preferences")),
    )
    op.create_index(
        op.f("ix_user_preferences_user_id"),
        "user_preferences",
        ["user_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_user_preferences_user_id"), table_name="user_preferences")
    op.drop_table("user_preferences")
    op.drop_table("users")
