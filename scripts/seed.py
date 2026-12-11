"""Seed the local demo user and default preferences.

Run after applying migrations:

    uv run python -m scripts.seed
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.config import get_settings
from app.db.models import User, UserPreference
from app.db.session import create_db


async def seed() -> None:
    settings = get_settings()
    engine, session_factory = create_db(settings)
    try:
        async with session_factory() as session:
            user = await session.scalar(select(User).order_by(User.id).limit(1))
            if user is not None:
                print(f"Local user already exists (id={user.id})")
                return

            user = User(display_name="Local user")
            user.preferences = UserPreference()
            session.add(user)
            await session.commit()
            print(f"Created local user (id={user.id}) with default preferences")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
