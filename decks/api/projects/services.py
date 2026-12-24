from collections.abc import Callable
from uuid import uuid4

from decks.agents.deck.services.writer_tasks import WriterTasks
from decks.api.projects.models import ProjectSummary
from decks.repos import ProjectRepositories, Repos


def new_project_id() -> str:
    return uuid4().hex


class ProjectService:
    def __init__(
        self,
        repositories: ProjectRepositories,
        tasks: WriterTasks,
        new_id: Callable[[], str] = new_project_id,
    ) -> None:
        self._repositories = repositories
        self._new_id = new_id
        self._tasks = tasks

    async def page(self, *, limit: int, offset: int) -> tuple[list[ProjectSummary], int]:
        return await self._page(limit, offset)

    async def create(self, name: str) -> ProjectSummary:
        repos = await self._repositories.create(self._new_id(), name)
        return await self._summary(repos)

    async def get(self, project_id: str) -> ProjectSummary:
        return await self._get(project_id)

    async def delete(self, project_id: str) -> None:
        repos = await self._repositories.for_project(project_id)
        await self._tasks.forget(repos.project_id)
        await self._repositories.delete(repos.project_id)

    async def _page(self, limit: int, offset: int) -> tuple[list[ProjectSummary], int]:
        summaries = [await self._get(project_id) for project_id in await self._repositories.ids()]
        summaries.sort(key=lambda s: (s.updated_at, s.info.id), reverse=True)
        return summaries[offset : offset + limit], len(summaries)

    async def _get(self, project_id: str) -> ProjectSummary:
        return await self._summary(await self._repositories.for_project(project_id))

    async def _summary(self, repos: Repos) -> ProjectSummary:
        deck = await repos.deck.find()
        info = await repos.project.load_info()
        plan = await repos.plan.get()
        if not info.name:
            info = info.model_copy(update={"name": plan.first_title})
        return ProjectSummary(
            info=info,
            phase=plan.phase(await repos.project.phase()),
            updated_at=await self._repositories.modified_at(repos.project_id),
            slide_count=len(deck.slides) if deck is not None else 0,
        )
