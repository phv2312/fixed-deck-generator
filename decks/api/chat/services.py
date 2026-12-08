from collections.abc import AsyncIterator

from agents import RunConfig

from decks.agents import ProjectContext, ProjectRunner
from decks.agents.catalog import SlideCatalog
from decks.agents.events import EventSink
from decks.agents.models import StreamEvent
from decks.api.chat.exceptions import ToolCallNotFoundError, ToolFieldNotFoundError
from decks.api.chat.models import ChatTranscript, FieldValue
from decks.repos import ProjectRepositories


class ChatHistoryService:
    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    async def transcript(self, project_id: str) -> ChatTranscript:
        repos = await self._repositories.for_project(project_id)
        items = await repos.chat.get_items()
        return ChatTranscript(items)

    async def field(self, project_id: str, call_id: str, key: str) -> FieldValue:
        values = (await self.transcript(project_id)).values_of(call_id)
        if values is None:
            raise ToolCallNotFoundError(project_id, call_id)
        if key not in values:
            raise ToolFieldNotFoundError(call_id, key)
        return values[key]


class ChatTurnService:
    def __init__(
        self,
        repositories: ProjectRepositories,
        runner: ProjectRunner,
        catalog: SlideCatalog,
        run_config: RunConfig,
    ) -> None:
        self._repositories = repositories
        self._runner = runner
        self._catalog = catalog
        self._run_config = run_config

    async def start(self, project_id: str, message: str) -> AsyncIterator[StreamEvent]:
        """Check the project, then return the events of the turn for ``message``.

        Raise ``ProjectNotFoundError`` before any event is sent, so
        that the caller can answer with an error status. The last event is always ``done``.
        """
        repos = await self._repositories.for_project(project_id)
        context = ProjectContext.create(
            repos,
            sink=EventSink(),
            slide_catalog=self._catalog,
            run_config=self._run_config,
        )
        return await self._runner.start(message, context)
