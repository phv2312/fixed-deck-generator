from decks.models.build import BuildState, Phase, ProjectInfo
from decks.repos.base import ModelRepository
from decks.repos.exceptions import ProjectNotFoundError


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

    async def phase(self) -> Phase:
        """The phase that the build wrote. ``Plan.phase`` tells the phase of the project."""
        return (await self._state.load() or BuildState()).phase

    async def set_phase(self, phase: Phase) -> None:
        await self._state.save(BuildState(phase=phase))
