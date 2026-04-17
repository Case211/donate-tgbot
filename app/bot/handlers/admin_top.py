from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import AdmCb
from app.bot.keyboards import top_kb
from app.bot.publisher import publish_leaderboard
from app.config import get_settings
from app.db.models import TopicBinding

router = Router(name="admin_top")


@router.callback_query(AdmCb.filter((F.section == "top") & (F.action == "open")))
async def open_top(cb: CallbackQuery) -> None:
    if cb.message:
        await cb.message.edit_text(
            "🏆 <b>Топ меценатов</b>\nОбновить леадерборд или перепостить заново.",
            reply_markup=top_kb(),
        )
    await cb.answer()


@router.callback_query(AdmCb.filter((F.section == "top") & (F.action == "refresh")))
async def refresh_top(cb: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    await publish_leaderboard(bot, session, get_settings().group_chat_id)
    await cb.answer("Обновлено")


@router.callback_query(AdmCb.filter((F.section == "top") & (F.action == "repost")))
async def repost_top(cb: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    # reset leaderboard_message_id so publisher creates a new message
    from sqlalchemy import select

    rows = await session.execute(
        select(TopicBinding).where(
            TopicBinding.chat_id == get_settings().group_chat_id, TopicBinding.role == "patrons"
        )
    )
    b = rows.scalar_one_or_none()
    if b:
        b.leaderboard_message_id = None
    await session.flush()
    await publish_leaderboard(bot, session, get_settings().group_chat_id)
    await cb.answer("Перепощено")
