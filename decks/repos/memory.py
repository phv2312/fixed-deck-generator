from decks.models.memory import ProjectMemory
from decks.repos.base import ModelRepository


class MemoryRepository:
    """The directives of one project."""

    def __init__(self, memory: ModelRepository[ProjectMemory]) -> None:
        self._memory = memory

    async def get(self) -> ProjectMemory:
        return await self._memory.load() or ProjectMemory()

    async def set_directives(self, directives: list[str]) -> ProjectMemory:
        # Validated again: each directive is one short line in a prompt.
        memory = ProjectMemory(directives=[" ".join(d.split()) for d in directives])
        await self._memory.save(memory)
        return memory
