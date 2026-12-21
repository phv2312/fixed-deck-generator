import asyncio

from decks.models.review import Publication, ReviewLog, Verdict
from decks.repos.base import ModelRepository


# Writers record verdicts in parallel, and each record reads, then writes.
class ReviewRepository:
    def __init__(
        self,
        log: ModelRepository[ReviewLog],
        publication: ModelRepository[Publication],
        lock: asyncio.Lock,
    ) -> None:
        self._log = log
        self._publication = publication
        self._lock = lock

    async def log(self) -> ReviewLog:
        return await self._log.load() or ReviewLog()

    async def record(self, verdict: Verdict) -> None:
        async with self._lock:
            log = await self.log()
            log.verdicts[verdict.hash] = verdict
            await self._log.save(log)

    async def override(self, hold_id: str) -> None:
        async with self._lock:
            log = await self.log()
            if hold_id not in log.overrides:
                log.overrides.append(hold_id)
                await self._log.save(log)

    async def publication(self) -> Publication | None:
        return await self._publication.load()

    async def publish(self, publication: Publication) -> None:
        """Write the one publication of the project. It takes the place of the one before."""
        await self._publication.save(publication)
