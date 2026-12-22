import asyncio
import time
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager


class PromptCacheWarmup:
    """Let one call fill a cold prompt cache before the calls that can read it start.

    Calls that start together on a cold cache each pay to write the same prompt.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._warm_until: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    @asynccontextmanager
    async def call(self, key: str, keep_seconds: float) -> AsyncGenerator[None]:
        """One model call of the prompt ``key``. A call that fails leaves the cache cold."""
        if keep_seconds <= 0:
            yield
            return
        lock = self._locks.setdefault(key, asyncio.Lock())
        leads = False
        if not self._warm(key):
            await lock.acquire()
            leads = not self._warm(key)
            if not leads:  # the call that this one waited for filled the cache
                lock.release()
        try:
            yield
            self._warm_until[key] = self._clock() + keep_seconds
        finally:
            if leads:
                lock.release()

    def _warm(self, key: str) -> bool:
        return key in self._warm_until and self._clock() < self._warm_until[key]
