from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Donation, Donor, Goal
from app.services.tribute import TributeDonation


@dataclass(slots=True)
class IngestResult:
    donation: Donation
    donor: Donor
    goal: Goal | None
    is_duplicate: bool


async def _upsert_donor(
    session: AsyncSession,
    tg_user_id: int | None,
    username: str | None,
    display_name: str | None,
) -> Donor:
    donor: Donor | None = None
    if tg_user_id is not None:
        donor = (await session.execute(select(Donor).where(Donor.tg_user_id == tg_user_id))).scalar_one_or_none()
    if donor is None and username:
        donor = (await session.execute(select(Donor).where(Donor.username == username))).scalar_one_or_none()
    if donor is None:
        donor = Donor(tg_user_id=tg_user_id, username=username, display_name=display_name)
        session.add(donor)
        await session.flush()
        return donor

    if tg_user_id is not None and donor.tg_user_id != tg_user_id:
        donor.tg_user_id = tg_user_id
    if username and donor.username != username:
        donor.username = username
    if display_name and donor.display_name != display_name:
        donor.display_name = display_name
    return donor


async def _select_goal_for(session: AsyncSession, currency: str) -> Goal | None:
    rows = await session.execute(
        select(Goal)
        .where(Goal.status == "active", Goal.currency == currency.upper())
        .order_by(Goal.created_at.desc())
    )
    return rows.scalars().first()


async def ingest_tribute(session: AsyncSession, payload: TributeDonation) -> IngestResult:
    existing = (
        await session.execute(
            select(Donation).where(Donation.tribute_payment_id == payload.payment_id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        donor = existing.donor or await _upsert_donor(
            session, payload.tg_user_id, payload.username, payload.display_name
        )
        goal = existing.goal
        return IngestResult(donation=existing, donor=donor, goal=goal, is_duplicate=True)

    donor = await _upsert_donor(session, payload.tg_user_id, payload.username, payload.display_name)
    goal = await _select_goal_for(session, payload.currency)

    donation = Donation(
        tribute_payment_id=payload.payment_id,
        goal_id=goal.id if goal else None,
        donor_id=donor.id,
        amount=payload.amount,
        currency=payload.currency.upper(),
        message=payload.message,
        source="tribute",
        created_at=payload.created_at or datetime.now(timezone.utc),
    )
    session.add(donation)
    await session.flush()

    if goal is not None:
        goal.collected_amount_cached = await _sum_for_goal(session, goal.id)

    return IngestResult(donation=donation, donor=donor, goal=goal, is_duplicate=False)


async def add_manual(
    session: AsyncSession,
    *,
    goal_id: int | None,
    tg_user_id: int | None,
    username: str | None,
    display_name: str | None,
    amount: float,
    currency: str,
    message: str | None,
) -> IngestResult:
    donor = await _upsert_donor(session, tg_user_id, username, display_name)
    goal = await session.get(Goal, goal_id) if goal_id else None
    donation = Donation(
        tribute_payment_id=None,
        goal_id=goal.id if goal else None,
        donor_id=donor.id,
        amount=amount,
        currency=currency.upper(),
        message=message,
        source="manual",
        created_at=datetime.now(timezone.utc),
    )
    session.add(donation)
    await session.flush()
    if goal is not None:
        goal.collected_amount_cached = await _sum_for_goal(session, goal.id)
    return IngestResult(donation=donation, donor=donor, goal=goal, is_duplicate=False)


async def _sum_for_goal(session: AsyncSession, goal_id: int) -> float:
    result = await session.execute(
        select(func.coalesce(func.sum(Donation.amount), 0)).where(Donation.goal_id == goal_id)
    )
    return float(result.scalar() or 0)


async def totals_by_currency(session: AsyncSession) -> dict[str, float]:
    rows = await session.execute(
        select(Donation.currency, func.coalesce(func.sum(Donation.amount), 0)).group_by(Donation.currency)
    )
    return {cur: float(total) for cur, total in rows.all()}


@dataclass(slots=True)
class DonorTotal:
    donor: Donor
    amount: float


async def top_donors(session: AsyncSession, currency: str, limit: int = 10) -> list[DonorTotal]:
    rows = await session.execute(
        select(Donor, func.coalesce(func.sum(Donation.amount), 0).label("total"))
        .join(Donation, Donation.donor_id == Donor.id)
        .where(Donation.currency == currency.upper())
        .group_by(Donor.id)
        .order_by(func.sum(Donation.amount).desc())
        .limit(limit)
    )
    return [DonorTotal(donor=donor, amount=float(total)) for donor, total in rows.all()]


async def stats_snapshot(session: AsyncSession) -> dict[str, float | int]:
    total_count = (await session.execute(select(func.count(Donation.id)))).scalar() or 0
    unique_donors = (
        await session.execute(select(func.count(func.distinct(Donation.donor_id))))
    ).scalar() or 0
    totals = await totals_by_currency(session)
    return {
        "count": int(total_count),
        "donors": int(unique_donors),
        "totals": totals,
    }
