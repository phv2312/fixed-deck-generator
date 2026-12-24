from decks.models.memory import ProjectMemory
from decks.repos import ProjectRepositories


class MemoryService:
    """Keep the standing directives that the user gives a project."""

    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    async def read(self, project_id: str) -> ProjectMemory:
        repos = await self._repositories.for_project(project_id)
        return await repos.memory.get()

    async def set_directives(self, project_id: str, directives: list[str]) -> ProjectMemory:
        repos = await self._repositories.for_project(project_id)
        return await repos.memory.set_directives(directives)
