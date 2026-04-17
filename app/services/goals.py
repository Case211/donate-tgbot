from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Goal


@dataclass(slots=True)
class GoalDraft:
    title: str
    currency: str
    target_amount: float
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    description: str | None = None
    donate_url: str | None = None


async def list_goals(session: AsyncSession) -> list[Goal]:
    rows = await session.execute(select(Goal).order_by(Goal.created_at.desc()))
    return list(rows.scalars().all())


async def get_goal(session: AsyncSession, goal_id: int) -> Goal | None:
    return await session.get(Goal, goal_id)


async def get_active_goal(session: AsyncSession) -> Goal | None:
    rows = await session.execute(
        select(Goal).where(Goal.status == "active").order_by(Goal.created_at.desc())
    )
    return rows.scalars().first()


async def create_goal(session: AsyncSession, draft: GoalDraft) -> Goal:
    goal = Goal(
        title=draft.title,
        description=draft.description,
        currency=draft.currency.upper(),
        target_amount=draft.target_amount,
        starts_at=draft.starts_at,
        ends_at=draft.ends_at,
        donate_url=draft.donate_url,
        status="draft",
    )
    session.add(goal)
    await session.flush()
    return goal


async def activate_goal(session: AsyncSession, goal_id: int) -> Goal | None:
    goal = await session.get(Goal, goal_id)
    if goal is None:
        return None
    rows = await session.execute(select(Goal).where(Goal.status == "active"))
    for other in rows.scalars():
        if other.id != goal.id:
            other.status = "finished"
    goal.status = "active"
    return goal


async def finish_goal(session: AsyncSession, goal_id: int) -> Goal | None:
    goal = await session.get(Goal, goal_id)
    if goal is None:
        return None
    goal.status = "finished"
    return goal


def progress_pct(goal: Goal) -> int:
    if not goal.target_amount:
        return 0
    pct = float(goal.collected_amount_cached) / float(goal.target_amount) * 100.0
    return max(0, min(100, int(round(pct))))
