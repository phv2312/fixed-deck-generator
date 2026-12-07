from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from decks.agents.exceptions import ProjectNotFoundError
from decks.agents.repos.assets import AssetRepository
from decks.agents.repos.base import ModelRepository
from decks.agents.repos.chat import ChatRepository
from decks.agents.repos.project import ProjectRepository
from decks.models.build import BuildState, ProjectInfo
from decks.models.plan import Plan
from decks.models.slides import Deck
from decks.storages.interface import FileStorage

PROJECT_FILE = "project.json"
STATE_FILE = "state.json"
PLAN_FILE = "plan.json"
DECK_FILE = "deck.json"


@dataclass(frozen=True)
class Repos:
    project_id: str
    
    project: ProjectRepository
    plan: ModelRepository[Plan]
    deck: ModelRepository[Deck]
    chat: ChatRepository
    assets: AssetRepository


class ProjectRepositories:
    def __init__(self, root: FileStorage, open_storage: Callable[[str], FileStorage]) -> None:
        self._root = root
        self._open_storage = open_storage

    async def for_project(self, project_id: str, *, must_exist: bool = True) -> Repos:
        if not project_id or project_id.startswith(".") or {"/", "\\"} & set(project_id):
            raise ProjectNotFoundError(project_id)
        if must_exist and not await self._root.exists(f"{project_id}/{PROJECT_FILE}"):
            raise ProjectNotFoundError(project_id)
        storage = self._open_storage(project_id)
        return Repos(
            project_id=project_id,
            project=ProjectRepository(
                project_id,
                ModelRepository(ProjectInfo, storage, PROJECT_FILE),
                ModelRepository(BuildState, storage, STATE_FILE),
            ),
            plan=ModelRepository(Plan, storage, PLAN_FILE),
            deck=ModelRepository(Deck, storage, DECK_FILE),
            chat=ChatRepository(project_id, storage),
            assets=AssetRepository(storage),
        )

    async def create(self, project_id: str, name: str) -> Repos:
        repos = await self.for_project(project_id, must_exist=False)
        await repos.project.create(name)
        return repos

    async def ids(self) -> list[str]:
        keys = [info.key.split("/") async for info in self._root.list_objects()]
        return sorted(parts[0] for parts in keys if parts[1:] == [PROJECT_FILE])

    async def modified_at(self, project_id: str) -> datetime:
        await self.for_project(project_id)
        return max(
            [
                info.modified_at
                async for info in self._root.list_objects(f"{project_id}/")
                if info.key.count("/") == 1
            ]
        )

    async def delete(self, project_id: str) -> None:
        await self.for_project(project_id)
        keys = [info.key async for info in self._root.list_objects(f"{project_id}/")]
        
        for key in sorted(keys, key=lambda k: k == f"{project_id}/{PROJECT_FILE}"):
            await self._root.delete(key)


__all__ = [
    "AssetRepository",
    "ChatRepository",
    "ModelRepository",
    "ProjectRepositories",
    "ProjectRepository",
    "Repos",
]
