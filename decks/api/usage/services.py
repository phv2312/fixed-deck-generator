from decks.models.usage import ProjectUsage
from decks.repos import ProjectRepositories


# The caller of `set_budget` must hold the write lock of the project.
class UsageService:
    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    async def get(self, project_id: str) -> ProjectUsage:
        repos = await self._repositories.for_project(project_id)
        return await repos.usage.get()

    async def set_budget(self, project_id: str, budget: int) -> ProjectUsage:
        repos = await self._repositories.for_project(project_id)
        return await repos.usage.set_budget(budget)
