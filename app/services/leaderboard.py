from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from typing import Awaitable, Callable

_MIN_INTERVAL_SEC = 5.0


class Debouncer:
    """Coalesce rapid-fire refresh requests into at most one call per interval.

    The pattern: `schedule(key, coro_factory)` — if no task is pending for
    `key`, it runs immediately. If one is pending, it is marked dirty and the
    coroutine re-runs once the cooldown expires.
    """

    def __init__(self, min_interval_sec: float = _MIN_INTERVAL_SEC) -> None:
        self._interval = min_interval_sec
        self._last_run: dict[str, float] = defaultdict(lambda: 0.0)
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._dirty: dict[str, bool] = defaultdict(bool)
        self._factories: dict[str, Callable[[], Awaitable[None]]] = {}

    def schedule(self, key: str, factory: Callable[[], Awaitable[None]]) -> None:
        self._factories[key] = factory
        self._dirty[key] = True
        if key in self._tasks and not self._tasks[key].done():
            return
        self._tasks[key] = asyncio.create_task(self._run(key))

    async def _run(self, key: str) -> None:
        while self._dirty[key]:
            wait = self._interval - (time.monotonic() - self._last_run[key])
            if wait > 0:
                await asyncio.sleep(wait)
            self._dirty[key] = False
            factory = self._factories.get(key)
            if factory is None:
                return
            try:
                await factory()
            finally:
                self._last_run[key] = time.monotonic()
