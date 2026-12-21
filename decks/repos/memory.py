import asyncio

from decks import limits
from decks.models.memory import KnowledgeEntry, ProjectMemory
from decks.repos.base import ModelRepository
from decks.repos.exceptions import KnowledgeLimitError, KnowledgeNotFoundError


class MemoryRepository:
    """The directives and the knowledge of one project."""

    def __init__(self, memory: ModelRepository[ProjectMemory], lock: asyncio.Lock) -> None:
        self._memory = memory
        self._lock = lock  # each change reads, then writes

    async def get(self) -> ProjectMemory:
        return await self._memory.load() or ProjectMemory()

    async def set_directives(self, directives: list[str]) -> ProjectMemory:
        async with self._lock:
            memory = await self.get()
            # Validated again: each directive is one short line in a prompt.
            lines = [" ".join(d.split()) for d in directives]
            changed = ProjectMemory(directives=lines, knowledge=memory.knowledge)
            await self._memory.save(changed)
            return changed

    async def add_knowledge(self, text: str, source: str) -> ProjectMemory:
        async with self._lock:
            memory = await self.get()
            if len(memory.knowledge) >= limits.KNOWLEDGE_ENTRIES.value:
                raise KnowledgeLimitError(limits.KNOWLEDGE_ENTRIES.value)
            entry = KnowledgeEntry(id=memory.next_entry_id, text=text, source=source)
            memory.knowledge.append(entry)
            await self._memory.save(memory)
            return memory

    async def remove_knowledge(self, entry_id: str) -> ProjectMemory:
        async with self._lock:
            memory = await self.get()
            entry = memory.entry(entry_id)
            if entry is None:
                raise KnowledgeNotFoundError(entry_id)
            memory.knowledge.remove(entry)
            await self._memory.save(memory)
            return memory
