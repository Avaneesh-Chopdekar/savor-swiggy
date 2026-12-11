"""Viewer preference repository tests."""

from __future__ import annotations

from app.config import Settings
from app.db.base import Base
from app.db.models import User, UserPreference
from app.db.session import create_db
from app.domain import DEFAULT_MEAL_BUDGET_PAISE, DietType
from app.repositories.preferences import PreferencesRepository


async def test_repository_reads_budget_and_diet(test_settings: Settings) -> None:
    engine, session_factory = create_db(test_settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            user = User(display_name="Viewer")
            user.preferences = UserPreference(
                meal_budget_paise=45_000,
                diet_type=DietType.VEGETARIAN.value,
            )
            session.add(user)
            await session.commit()

        async with session_factory() as session:
            preferences = await PreferencesRepository(session).get_viewer_preferences()

        assert preferences.meal_budget_paise == 45_000
        assert preferences.diet_type is DietType.VEGETARIAN
        assert preferences.prefers_vegetarian is True
    finally:
        await engine.dispose()


async def test_repository_falls_back_to_defaults(test_settings: Settings) -> None:
    engine, session_factory = create_db(test_settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            preferences = await PreferencesRepository(session).get_viewer_preferences()

        assert preferences.meal_budget_paise == DEFAULT_MEAL_BUDGET_PAISE
        assert preferences.diet_type is DietType.ANY
        assert preferences.prefers_vegetarian is False
    finally:
        await engine.dispose()
