from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from aiohttp import web
from alembic import command
from alembic.config import Config as AlembicConfig

from app.bot.dispatcher import build_bot, build_dispatcher
from app.config import get_settings
from app.web.tribute_webhook import healthcheck, make_tribute_handler

log = logging.getLogger(__name__)


def _run_migrations() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = AlembicConfig(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "app" / "db" / "migrations"))
    # alembic's sync URL must come from the async URL with the driver stripped.
    sync_url = get_settings().database_url.replace("+aiosqlite", "")
    cfg.set_main_option("sqlalchemy.url", sync_url)
    data_dir = Path("./data")
    data_dir.mkdir(parents=True, exist_ok=True)
    command.upgrade(cfg, "head")


async def _runner() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    _run_migrations()

    settings = get_settings()
    bot = build_bot()
    dp = build_dispatcher()

    app = web.Application()
    app.router.add_post(settings.tribute_webhook_path, make_tribute_handler(bot))
    app.router.add_get("/healthz", healthcheck)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, settings.web_host, settings.web_port)
    await site.start()
    log.info("tribute webhook listening on %s:%s%s", settings.web_host, settings.web_port, settings.tribute_webhook_path)

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, handle_signals=True)
    finally:
        await runner.cleanup()
        await bot.session.close()


def run() -> None:
    asyncio.run(_runner())


if __name__ == "__main__":
    run()
