"""Local user profile and meal preferences."""

from __future__ import annotations

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Integer, String, text
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin
from app.domain import DietType


class User(TimestampMixin, Base):
    """A local Savor user.

    The first milestone is single-user, but the schema is user-scoped so a
    multi-user flow can be added without restructuring the data.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        default="Local user",
        server_default=text("'Local user'"),
    )

    preferences: Mapped[UserPreference | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="selectin",
    )


class UserPreference(TimestampMixin, Base):
    """Budget, nutrition, and dietary preferences for a user."""

    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint("meal_budget_paise >= 0", name="meal_budget_non_negative"),
        CheckConstraint("daily_calorie_target >= 0", name="calorie_target_non_negative"),
        CheckConstraint("protein_target_g >= 0", name="protein_target_non_negative"),
        CheckConstraint(
            "diet_type IN ('any', 'vegetarian', 'vegan', 'eggetarian')",
            name="diet_type_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    meal_budget_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30_000,
        server_default="30000",
    )
    daily_calorie_target: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2_000,
        server_default="2000",
    )
    protein_target_g: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=60,
        server_default="60",
    )
    diet_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=DietType.ANY.value,
        server_default=text("'any'"),
    )
    allergens: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(JSON),
        nullable=False,
        default=list,
    )

    user: Mapped[User] = relationship(back_populates="preferences")
