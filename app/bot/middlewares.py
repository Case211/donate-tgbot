from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject

from app.config import get_settings
from app.db.base import session_scope


class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with session_scope() as session:
            data["session"] = session
            return await handler(event, data)


class AdminGuardMiddleware(BaseMiddleware):
    """Denies any `adm:*` callback that doesn't come from an admin."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery) and (event.data or "").startswith("adm:"):
            admins = set(get_settings().admin_user_ids)
            if not event.from_user or event.from_user.id not in admins:
                await event.answer("Доступ только для админов", show_alert=True)
                return None
        return await handler(event, data)
