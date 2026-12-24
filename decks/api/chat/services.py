from collections.abc import AsyncIterator

from decks.agents import ProjectContext, ProjectRunner
from decks.agents.context import LayoutChecks
from decks.agents.models import StreamEvent
from decks.api.chat.models import ChatTranscript
from decks.repos import ProjectRepositories


class ChatHistoryService:
    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    async def transcript(self, project_id: str) -> ChatTranscript:
        repos = await self._repositories.for_project(project_id)
        return await ChatTranscript.load(repos)


class ChatTurnService:
    def __init__(
        self,
        repositories: ProjectRepositories,
        runner: ProjectRunner,
        checker: LayoutChecks,
    ) -> None:
        self._repositories = repositories
        self._runner = runner
        self._checker = checker

    async def start(self, project_id: str, message: str) -> AsyncIterator[StreamEvent]:
        """Check the project, then return the events of the turn for ``message``.

        Raise ``ProjectNotFoundError`` or ``TokenBudgetExceededError`` before any event is sent,
        so that the caller can answer with an error status. The last event is always ``done``.
        """
        repos = await self._repositories.for_project(project_id)
        await repos.usage.ensure_available()
        context = ProjectContext.create(repos, checker=self._checker)
        return await self._runner.start(message, context)
