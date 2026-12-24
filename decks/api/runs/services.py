from decks.agents.deck.services.writer_tasks import WriterTasks
from decks.api.runs.models import RunSnapshot, SlideProgress
from decks.repos import ProjectRepositories


class RunService:
    """What the writers of a project do now."""

    def __init__(self, repositories: ProjectRepositories, tasks: WriterTasks) -> None:
        self._repositories = repositories
        self._tasks = tasks

    async def read(self, project_id: str) -> RunSnapshot:
        repos = await self._repositories.for_project(project_id)
        plan = await repos.plan.get()
        deck = await repos.deck.find()
        slides = []
        for planned in plan.slides:
            slide = deck.slide(planned.id) if deck else None
            slides.append(SlideProgress(planned.id, slide.html if slide else None))
        return RunSnapshot(self._tasks.running(project_id), slides)

    async def cancel(self, project_id: str) -> RunSnapshot:
        await self._repositories.for_project(project_id)
        await self._tasks.stop(project_id)
        return await self.read(project_id)
