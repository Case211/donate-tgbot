from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import leaderboard_kb, progress_kb
from app.bot.render import render_leaderboard, render_progress, render_thank_you
from app.db.models import Donation, Donor, Goal, TopicBinding
from app.services.donations import DonorTotal, top_donors
from app.services.goals import get_active_goal

log = logging.getLogger(__name__)


async def _binding(session: AsyncSession, chat_id: int, role: str) -> TopicBinding | None:
    row = await session.execute(
        select(TopicBinding).where(TopicBinding.chat_id == chat_id, TopicBinding.role == role)
    )
    return row.scalar_one_or_none()


async def publish_progress(bot: Bot, session: AsyncSession, goal: Goal, chat_id: int) -> Goal:
    binding = await _binding(session, chat_id, "progress")
    if binding is None:
        raise RuntimeError("progress topic is not bound — привяжите через админку")

    text = render_progress(goal)
    kb = progress_kb(goal.donate_url, goal.currency)

    if goal.progress_message_id and goal.chat_id == chat_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=goal.progress_message_id,
                text=text,
                parse_mode="HTML",
                reply_markup=kb,
            )
            return goal
        except TelegramBadRequest as exc:
            log.info("edit failed (%s), reposting", exc.message)

    sent = await bot.send_message(
        chat_id=chat_id,
        message_thread_id=binding.thread_id,
        text=text,
        parse_mode="HTML",
        reply_markup=kb,
    )
    try:
        await bot.pin_chat_message(chat_id=chat_id, message_id=sent.message_id, disable_notification=True)
    except TelegramBadRequest as exc:
        log.warning("pin failed: %s", exc.message)

    goal.chat_id = chat_id
    goal.progress_thread_id = binding.thread_id
    goal.progress_message_id = sent.message_id
    return goal


async def refresh_progress(bot: Bot, session: AsyncSession, chat_id: int) -> None:
    goal = await get_active_goal(session)
    if goal is None:
        return
    await publish_progress(bot, session, goal, chat_id)


async def publish_leaderboard(bot: Bot, session: AsyncSession, chat_id: int) -> None:
    binding = await _binding(session, chat_id, "patrons")
    if binding is None:
        return

    currencies = ["RUB", "USD", "EUR"]
    data: dict[str, list[DonorTotal]] = {}
    for cur in currencies:
        entries = await top_donors(session, cur, limit=10)
        if entries:
            data[cur] = entries

    active = await get_active_goal(session)
    text = render_leaderboard(data)
    kb = leaderboard_kb(active.donate_url if active else None)

    if binding.leaderboard_message_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=binding.leaderboard_message_id,
                text=text,
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
        except TelegramBadRequest as exc:
            log.info("leaderboard edit failed (%s), reposting", exc.message)

    sent = await bot.send_message(
        chat_id=chat_id,
        message_thread_id=binding.thread_id,
        text=text,
        parse_mode="HTML",
        reply_markup=kb,
    )
    binding.leaderboard_message_id = sent.message_id


async def post_thank_you(bot: Bot, session: AsyncSession, chat_id: int, donor: Donor, donation: Donation) -> None:
    binding = await _binding(session, chat_id, "patrons")
    if binding is None:
        return
    try:
        await bot.send_message(
            chat_id=chat_id,
            message_thread_id=binding.thread_id,
            text=render_thank_you(donor, donation),
            parse_mode="HTML",
        )
    except TelegramBadRequest as exc:
        log.warning("thank-you failed: %s", exc.message)
