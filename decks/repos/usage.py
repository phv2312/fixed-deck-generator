import asyncio

import structlog

from decks.models.usage import ProjectUsage, TokenUsage
from decks.repos.base import ModelRepository
from decks.repos.exceptions import TokenBudgetExceededError

logger = structlog.get_logger()


# `add` and `set_budget` read, then write. A background run and a request can do that at once.
class UsageRepository:
    def __init__(
        self,
        project_id: str,
        usage: ModelRepository[ProjectUsage],
        default_budget: int,
        lock: asyncio.Lock,
    ) -> None:
        self._project_id = project_id
        self._usage = usage
        self._default_budget = default_budget
        self._lock = lock

    async def get(self) -> ProjectUsage:
        """The stored usage. A project that used nothing has the default budget."""
        return await self._usage.load() or ProjectUsage(budget=self._default_budget)

    async def add(self, usage: TokenUsage) -> ProjectUsage:
        async with self._lock:
            stored = await self.get()
            if not usage.requests:
                return stored
            updated = stored.with_added(usage)
            await self._usage.save(updated)
            return updated

    async def record(self, usage: TokenUsage) -> ProjectUsage | None:
        """Store tokens that are already used. A failed write is logged and never raised.

        Use it where the work is done and the result must not be lost, for example in ``finally``.
        """
        try:
            return await self.add(usage)
        except Exception:
            logger.exception("usage_not_stored", project_id=self._project_id)
            return None

    async def set_budget(self, budget: int) -> ProjectUsage:
        async with self._lock:
            updated = (await self.get()).with_budget(budget)
            await self._usage.save(updated)
            return updated

    async def ensure_available(self, pending: TokenUsage | None = None) -> None:
        """Raise when the budget is used up. ``pending`` is usage that is not stored yet."""
        usage = await self.get()
        if pending is not None:
            usage = usage.with_added(pending)
        if usage.exceeded:
            raise TokenBudgetExceededError(self._project_id, usage.used.total, usage.budget)
