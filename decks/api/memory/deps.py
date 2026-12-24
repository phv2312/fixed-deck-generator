from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.api.memory.services import MemoryService


async def get_memory_service(container: ContainerDep) -> MemoryService:
    return MemoryService(container.repositories)


MemoryServiceDep = Annotated[MemoryService, Depends(get_memory_service)]
