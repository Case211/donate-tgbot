from __future__ import annotations

import os

os.environ.setdefault("BOT_TOKEN", "0:test")
os.environ.setdefault("ADMIN_USER_IDS", "1")
os.environ.setdefault("GROUP_CHAT_ID", "-1001234567890")
os.environ.setdefault("TRIBUTE_WEBHOOK_SECRET", "topsecret")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
