import asyncio
from collections.abc import Mapping

import structlog
from agents import RunConfig

from decks.agents.context import ProjectContext
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.runner import ProjectRunner
from decks.exceptions import AppError
from decks.jobs.models import ORCHESTRATOR
from decks.jobs.repos import InboxRepository
from decks.jobs.services import DeckJobs
from decks.repos import ProjectRepositories

logger = structlog.get_logger()

MAX_WAKES = 3  # turns that the deck agent takes on its own after the user last said something


class Orchestrator:
    """Wake the deck agent for a turn without a user message, to answer the reports."""

    def __init__(
        self,
        runner: ProjectRunner,
        jobs: DeckJobs,
        inbox: InboxRepository,
        repositories: ProjectRepositories,
        *,
        writer: SlideWriter,
        run_config: RunConfig,
        locks: Mapping[str, asyncio.Lock],
    ) -> None:
        self._runner = runner
        self._jobs = jobs
        self._inbox = inbox
        self._repositories = repositories
        self._writer = writer
        self._run_config = run_config
        self._locks = locks
        self._tasks: dict[str, asyncio.Task[None]] = {}  # by project
        self._again: set[str] = set()  # projects that got a report during their turn

    def busy(self, project_id: str) -> bool:
        return project_id in self._tasks

    def schedule(self, project_id: str) -> None:
        if project_id in self._tasks:
            self._again.add(project_id)
            return
        self._tasks[project_id] = asyncio.create_task(self._run(project_id))

    async def shutdown(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
            await asyncio.wait([task])

    async def _run(self, project_id: str) -> None:
        try:
            while True:
                self._again.discard(project_id)
                await self._turn(project_id)
                if project_id not in self._again:
                    return
        except AppError as error:  # the project is gone, or its budget is used up
            logger.warning("wake_refused", project_id=project_id, error=str(error))
        except Exception:
            logger.exception("wake_failed", project_id=project_id)
        finally:
            del self._tasks[project_id]

    async def _turn(self, project_id: str) -> None:
        """One turn under the project lock, like a chat turn."""
        async with self._locks[project_id]:
            repos = await self._repositories.for_project(project_id)
            if not await self._inbox.pending(project_id, ORCHESTRATOR):
                return
            wakes = await self._inbox.wakes(project_id)
            if wakes >= MAX_WAKES:  # the reports wait for the next message of the user
                return
            await repos.usage.ensure_available()
            await self._inbox.set_wakes(project_id, wakes + 1)
            context = ProjectContext.create(
                repos, writer=self._writer, run_config=self._run_config, jobs=self._jobs
            )
            async for _ in await self._runner.start(None, context):
                pass  # no client listens: the chat history has the reply
