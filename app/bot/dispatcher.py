from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.middlewares import AdminGuardMiddleware, DbSessionMiddleware
from app.config import get_settings


def build_bot() -> Bot:
    settings = get_settings()
    return Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())

    # order matters: admin guard before db session so we don't open a tx for denied callbacks
    dp.callback_query.middleware(AdminGuardMiddleware())
    dp.message.middleware(DbSessionMiddleware())
    dp.callback_query.middleware(DbSessionMiddleware())

    from app.bot.handlers import (
        admin_donation,
        admin_entry,
        admin_goals,
        admin_settings,
        admin_stats,
        admin_top,
        admin_topics,
        start,
    )

    dp.include_router(start.router)
    dp.include_router(admin_entry.router)
    dp.include_router(admin_goals.router)
    dp.include_router(admin_topics.router)
    dp.include_router(admin_donation.router)
    dp.include_router(admin_stats.router)
    dp.include_router(admin_settings.router)
    dp.include_router(admin_top.router)

    return dp
