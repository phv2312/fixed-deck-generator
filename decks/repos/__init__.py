import asyncio
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from decks import limits
from decks.models.build import BuildState, ProjectInfo
from decks.models.memory import ProjectMemory
from decks.models.usage import ProjectUsage
from decks.repos.assets import AssetRepository
from decks.repos.base import ModelRepository
from decks.repos.conversation import ConversationRepository
from decks.repos.deck import DeckRepository
from decks.repos.exceptions import ProjectNotFoundError
from decks.repos.memory import MemoryRepository
from decks.repos.plan import PlanRepository
from decks.repos.project import ProjectRepository
from decks.repos.usage import UsageRepository
from decks.storages.interface import FileStorage

PROJECT_FILE = "project.json"
STATE_FILE = "state.json"
PLAN_FILE = "plan.json"
DECK_FILE = "deck.json"
USAGE_FILE = "usage.json"
MEMORY_FILE = "memory.json"


@dataclass(frozen=True)
class Repos:
    project_id: str

    project: ProjectRepository
    plan: PlanRepository
    deck: DeckRepository
    conversation: ConversationRepository
    assets: AssetRepository
    usage: UsageRepository
    memory: MemoryRepository


class ProjectRepositories:
    def __init__(
        self,
        root: FileStorage,
        open_storage: Callable[[str], FileStorage],
        *,
        token_budget: int = limits.TOKEN_BUDGET.value,
    ) -> None:
        self._root = root
        self._open_storage = open_storage
        self._token_budget = token_budget
        self._usage_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._memory_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._deck_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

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
            plan=PlanRepository(storage, PLAN_FILE),
            deck=DeckRepository(storage, DECK_FILE, self._deck_locks[project_id]),
            conversation=ConversationRepository(storage),
            assets=AssetRepository(storage),
            usage=UsageRepository(
                project_id,
                ModelRepository(ProjectUsage, storage, USAGE_FILE),
                self._token_budget,
                self._usage_locks[project_id],
            ),
            memory=MemoryRepository(
                ModelRepository(ProjectMemory, storage, MEMORY_FILE),
                self._memory_locks[project_id],
            ),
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
    "ConversationRepository",
    "DeckRepository",
    "MemoryRepository",
    "ModelRepository",
    "PlanRepository",
    "ProjectRepositories",
    "ProjectRepository",
    "Repos",
]
