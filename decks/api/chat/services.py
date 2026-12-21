from collections.abc import AsyncIterator

from agents import RunConfig

from decks.agents import ProjectContext, ProjectRunner
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.events import EventSink
from decks.agents.models import StreamEvent
from decks.api.chat.models import ChatTranscript
from decks.jobs.services import DeckJobs
from decks.repos import ProjectRepositories


class ChatHistoryService:
    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    async def transcript(self, project_id: str) -> ChatTranscript:
        repos = await self._repositories.for_project(project_id)
        items = await repos.chat.get_items()
        return ChatTranscript(items)


class ChatTurnService:
    def __init__(
        self,
        repositories: ProjectRepositories,
        runner: ProjectRunner,
        writer: SlideWriter,
        run_config: RunConfig,
        jobs: DeckJobs,
    ) -> None:
        self._repositories = repositories
        self._runner = runner
        self._writer = writer
        self._run_config = run_config
        self._jobs = jobs

    async def start(self, project_id: str, message: str) -> AsyncIterator[StreamEvent]:
        """Check the project, then return the events of the turn for ``message``.

        Raise ``ProjectNotFoundError`` or ``TokenBudgetExceededError`` before any event is sent,
        so that the caller can answer with an error status. The last event is always ``done``.
        """
        repos = await self._repositories.for_project(project_id)
        await repos.usage.ensure_available()
        await self._jobs.user_spoke(project_id)
        context = ProjectContext.create(
            repos,
            sink=EventSink(),
            writer=self._writer,
            run_config=self._run_config,
            jobs=self._jobs,
        )
        return await self._runner.start(message, context)
