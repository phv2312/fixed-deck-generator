import asyncio

import pytest

from decks.agents.deck.services.warmup import PromptCacheWarmup


async def run(warmup: PromptCacheWarmup, keep: float, calls: int) -> list[str]:
    log: list[str] = []

    async def call(name: int) -> None:
        async with warmup.call("model", keep):
            log.append(f"start {name}")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            log.append(f"end {name}")

    await asyncio.gather(*(call(i) for i in range(calls)))
    return log


async def test_one_call_fills_a_cold_cache_before_the_others_start() -> None:
    log = await run(PromptCacheWarmup(), 60, 3)

    assert log[:2] == ["start 0", "end 0"]
    assert log[2:4] == ["start 1", "start 2"]  # together: none waits for the other


async def test_a_backend_without_a_cache_time_never_waits() -> None:
    log = await run(PromptCacheWarmup(), 0, 2)

    assert log[:2] == ["start 0", "start 1"]


async def test_an_old_cache_is_cold_again() -> None:
    now = [0.0]
    warmup = PromptCacheWarmup(clock=lambda: now[0])
    await run(warmup, 60, 1)
    now[0] = 61

    log = await run(warmup, 60, 2)

    assert log[:2] == ["start 0", "end 0"]


async def test_a_failed_call_leaves_the_cache_cold() -> None:
    warmup = PromptCacheWarmup()
    with pytest.raises(RuntimeError):
        async with warmup.call("model", 60):
            raise RuntimeError

    log = await run(warmup, 60, 2)

    assert log[:2] == ["start 0", "end 0"]
