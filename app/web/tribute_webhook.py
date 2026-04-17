from __future__ import annotations

import json
import logging

from aiogram import Bot
from aiohttp import web
from sqlalchemy import select

from app.bot.publisher import post_thank_you, publish_leaderboard, refresh_progress
from app.config import get_settings
from app.db.base import session_scope
from app.db.models import Setting
from app.services.donations import ingest_tribute
from app.services.tribute import (
    TributeSignatureError,
    parse_payload,
    verify_signature,
)

log = logging.getLogger(__name__)

SIGNATURE_HEADERS = ("trbt-signature", "tribute-signature", "x-signature", "x-tribute-signature")


async def _effective_secret() -> str:
    settings = get_settings()
    # DB override (set via admin panel) takes precedence over env.
    async with session_scope() as session:
        row = await session.execute(select(Setting).where(Setting.key == "tribute_webhook_secret"))
        override = row.scalar_one_or_none()
        if override and override.value:
            return override.value
    return settings.tribute_webhook_secret


def _extract_signature(headers) -> str | None:
    for name in SIGNATURE_HEADERS:
        val = headers.get(name)
        if val:
            return val
    return None


def make_tribute_handler(bot: Bot):
    async def handler(request: web.Request) -> web.Response:
        raw = await request.read()
        secret = await _effective_secret()
        try:
            verify_signature(raw, _extract_signature(request.headers), secret)
        except TributeSignatureError as exc:
            log.warning("tribute signature rejected: %s", exc)
            return web.Response(status=401, text=str(exc))

        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError as exc:
            return web.Response(status=400, text=f"invalid json: {exc}")

        try:
            parsed = parse_payload(payload)
        except (ValueError, KeyError) as exc:
            return web.Response(status=400, text=f"bad payload: {exc}")

        settings = get_settings()
        async with session_scope() as session:
            result = await ingest_tribute(session, parsed)

            if result.is_duplicate:
                return web.Response(status=200, text="duplicate")

            chat_id = settings.group_chat_id
            try:
                await refresh_progress(bot, session, chat_id)
            except Exception as exc:
                log.exception("progress refresh failed: %s", exc)
            try:
                await publish_leaderboard(bot, session, chat_id)
            except Exception as exc:
                log.exception("leaderboard refresh failed: %s", exc)

            thank_flag_row = await session.execute(
                select(Setting).where(Setting.key == "thank_enabled")
            )
            thank_flag = thank_flag_row.scalar_one_or_none()
            if thank_flag is None or thank_flag.value == "1":
                try:
                    await post_thank_you(bot, session, chat_id, result.donor, result.donation)
                except Exception as exc:
                    log.exception("thank-you failed: %s", exc)

        return web.Response(status=200, text="ok")

    return handler


async def healthcheck(_: web.Request) -> web.Response:
    return web.Response(status=200, text="ok")
