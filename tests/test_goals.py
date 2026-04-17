from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.base import Base
from app.db.models import Donation, Goal
from app.services.donations import add_manual, top_donors
from app.services.goals import GoalDraft, activate_goal, create_goal, get_active_goal
from sqlalchemy.ext.asyncio import async_sessionmaker


@pytest.fixture
async def sessionmaker():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_create_and_activate_goal(sessionmaker) -> None:
    async with sessionmaker() as session:
        goal = await create_goal(
            session,
            GoalDraft(title="x", currency="RUB", target_amount=1000),
        )
        await session.commit()
        assert goal.id is not None
        assert goal.status == "draft"

        await activate_goal(session, goal.id)
        await session.commit()

        active = await get_active_goal(session)
        assert active is not None
        assert active.id == goal.id


async def test_manual_donation_updates_cached_total(sessionmaker) -> None:
    async with sessionmaker() as session:
        goal = await create_goal(session, GoalDraft(title="x", currency="RUB", target_amount=10000))
        await activate_goal(session, goal.id)
        await session.commit()

        await add_manual(
            session,
            goal_id=goal.id,
            tg_user_id=1,
            username="a",
            display_name=None,
            amount=1500,
            currency="RUB",
            message=None,
        )
        await session.commit()

        refreshed = await session.get(Goal, goal.id)
        assert float(refreshed.collected_amount_cached) == 1500.0


async def test_top_donors_orders_by_sum(sessionmaker) -> None:
    async with sessionmaker() as session:
        goal = await create_goal(session, GoalDraft(title="x", currency="RUB", target_amount=10000))
        await activate_goal(session, goal.id)
        await session.commit()

        for name, amount in [("a", 100), ("b", 500), ("c", 250), ("b", 100)]:
            await add_manual(
                session,
                goal_id=goal.id,
                tg_user_id=None,
                username=name,
                display_name=None,
                amount=amount,
                currency="RUB",
                message=None,
            )
        await session.commit()

        top = await top_donors(session, "RUB", limit=5)
        assert [(t.donor.username, t.amount) for t in top] == [
            ("b", 600.0),
            ("c", 250.0),
            ("a", 100.0),
        ]
