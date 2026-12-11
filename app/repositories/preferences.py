"""Persistence access for local viewer preferences."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UserPreference
from app.domain import DietType, ViewerPreferences


class PreferencesRepository:
    """Read the preferences that drive discovery.

    The first milestone is single-user, so the repository returns the first
    preference row. The table is still user-scoped for a later multi-user flow.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_viewer_preferences(self) -> ViewerPreferences:
        preference = await self._session.scalar(
            select(UserPreference).order_by(UserPreference.id).limit(1)
        )
        if preference is None:
            return ViewerPreferences()

        try:
            diet_type = DietType(preference.diet_type)
        except ValueError:
            diet_type = DietType.ANY

        return ViewerPreferences(
            meal_budget_paise=preference.meal_budget_paise,
            diet_type=diet_type,
            daily_calorie_target=preference.daily_calorie_target,
            protein_target_g=preference.protein_target_g,
        )
