from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import UserCb
from app.bot.keyboards import welcome_kb
from app.bot.render import render_leaderboard
from app.config import get_settings
from app.services.donations import DonorTotal, top_donors
from app.services.goals import get_active_goal

router = Router(name="start")


def _is_admin(user_id: int | None) -> bool:
    if user_id is None:
        return False
    return user_id in set(get_settings().admin_user_ids)


@router.message(CommandStart())
async def on_start(message: Message, session: AsyncSession) -> None:
    active = await get_active_goal(session)
    greeting = (
        "👋 Привет! Это бот проекта — здесь можно поддержать нас и посмотреть топ меценатов."
    )
    if active:
        greeting += f"\n\n🎯 Сейчас собираем на <b>{active.title}</b>."

    await message.answer(
        greeting,
        reply_markup=welcome_kb(
            donate_url=active.donate_url if active else None,
            is_admin=_is_admin(message.from_user.id if message.from_user else None),
        ),
    )


@router.callback_query(UserCb.filter(F.action == "top"))
async def on_top(cb: CallbackQuery, session: AsyncSession) -> None:
    data: dict[str, list[DonorTotal]] = {}
    for cur in ("RUB", "USD", "EUR"):
        entries = await top_donors(session, cur, limit=10)
        if entries:
            data[cur] = entries
    text = render_leaderboard(data)
    active = await get_active_goal(session)
    if cb.message:
        await cb.message.edit_text(
            text,
            reply_markup=welcome_kb(
                donate_url=active.donate_url if active else None,
                is_admin=_is_admin(cb.from_user.id if cb.from_user else None),
            ),
        )
    await cb.answer()


@router.callback_query(UserCb.filter(F.action == "noop"))
async def on_noop(cb: CallbackQuery) -> None:
    await cb.answer()
