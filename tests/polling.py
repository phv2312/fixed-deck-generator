"""The one place where a test waits for code that gives no signal."""

import asyncio
import inspect
from collections.abc import Awaitable, Callable


async def until(done: Callable[[], bool | Awaitable[bool]], *, timeout: float = 5) -> None:
    """Poll ``done`` until it is true. Fail after ``timeout`` seconds."""
    async with asyncio.timeout(timeout):
        while True:
            result = done()
            if await result if inspect.isawaitable(result) else result:
                return
            await asyncio.sleep(0.01)
