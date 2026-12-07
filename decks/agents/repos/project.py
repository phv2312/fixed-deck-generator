from decks.agents.exceptions import ProjectNotFoundError
from decks.agents.repos.base import ModelRepository
from decks.models.build import BuildState, ProjectInfo


class ProjectRepository:
    def __init__(
        self,
        project_id: str,
        info: ModelRepository[ProjectInfo],
        state: ModelRepository[BuildState],
    ) -> None:
        self._project_id = project_id
        self._info = info
        self._state = state

    async def create(self, name: str) -> ProjectInfo:
        info = ProjectInfo(id=self._project_id, name=name)
        await self._info.save(info)
        await self._state.save(BuildState())
        return info

    async def load_info(self) -> ProjectInfo:
        info = await self._info.load()
        if info is None:
            raise ProjectNotFoundError(self._project_id)
        return info

    async def load_state(self) -> BuildState:
        return await self._state.load() or BuildState()

    async def save_state(self, state: BuildState) -> None:
        await self._state.save(state)
