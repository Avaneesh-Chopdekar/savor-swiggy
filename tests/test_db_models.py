"""ORM model round-trip tests."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.base import Base
from app.db.models import User, UserPreference
from app.db.session import create_db


async def test_user_and_preferences_round_trip(test_settings: Settings) -> None:
    engine, session_factory = create_db(test_settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            user = User(display_name="Test user")
            user.preferences = UserPreference()
            session.add(user)
            await session.commit()

        async with session_factory() as session:
            loaded = await session.scalar(select(User).where(User.display_name == "Test user"))
            assert loaded is not None
            assert loaded.preferences is not None
            assert loaded.preferences.meal_budget_paise == 30_000
            assert loaded.preferences.daily_calorie_target == 2_000
            assert loaded.preferences.diet_type == "any"
            assert loaded.preferences.allergens == []
    finally:
        await engine.dispose()


async def test_preferences_are_owned_by_a_user(test_settings: Settings) -> None:
    engine, session_factory = create_db(test_settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            user = User(display_name="Owner")
            user.preferences = UserPreference(meal_budget_paise=45_000)
            session.add(user)
            await session.commit()

        async with AsyncSession(engine) as session:
            preference = await session.scalar(select(UserPreference))
            assert preference is not None
            assert preference.meal_budget_paise == 45_000
    finally:
        await engine.dispose()
