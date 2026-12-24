import asyncio

import structlog
from pydantic_ai_harness.sub_agents import DelegationTasks

from decks.models.build import Phase
from decks.repos import Repos

logger = structlog.get_logger()


class WriterTasks:
    """The writer tasks of one project."""

    def __init__(self, tasks: DelegationTasks) -> None:
        self._tasks = tasks

    def running(self, project_id: str) -> int:
        return self._tasks.running_count(project_id)

    async def phase(self, repos: Repos) -> Phase:
        plan = await repos.plan.get()
        deck = await repos.deck.find()
        return plan.phase(deck, writing=self.running(repos.project_id) > 0)

    async def stop(self, project_id: str) -> None:
        """Cancel every writer of the project, all at once, so that none goes on meanwhile."""
        running = [
            record.id
            for record in self._tasks.records.values()
            if record.conversation_id == project_id and record.status == "running"
        ]
        results = await asyncio.gather(
            *(self._tasks.cancel(task_id) for task_id in running), return_exceptions=True
        )
        for result in results:
            if isinstance(result, RuntimeError):
                logger.warning("writer_still_stopping", error=str(result))
            elif isinstance(result, BaseException):
                raise result

    async def forget(self, project_id: str) -> None:
        """Stop the writers of a deleted project and drop their records."""
        await self.stop(project_id)
        await self._tasks.delete(project_id)
