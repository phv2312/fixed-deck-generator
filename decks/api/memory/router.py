from fastapi import APIRouter

from decks.api.memory.deps import MemoryServiceDep
from decks.api.memory.openapi.descriptions import MemoryDocs
from decks.api.memory.openapi.responses import MemoryResponses
from decks.api.memory.payloads import DirectivesUpdate, MemoryResponse
from decks.api.payloads import ProjectId

router = APIRouter()


@router.get(
    "/{project_id}/memory",
    summary=MemoryDocs.READ.summary,
    description=MemoryDocs.READ.description,
    response_model=MemoryResponse,
    responses=MemoryResponses.READ,
)
async def read_memory(project_id: ProjectId, memory: MemoryServiceDep) -> MemoryResponse:
    return MemoryResponse.from_memory(await memory.read(project_id))


@router.put(
    "/{project_id}/directives",
    summary=MemoryDocs.DIRECTIVES.summary,
    description=MemoryDocs.DIRECTIVES.description,
    response_model=MemoryResponse,
    responses=MemoryResponses.READ,
)
async def set_directives(
    project_id: ProjectId, body: DirectivesUpdate, memory: MemoryServiceDep
) -> MemoryResponse:
    return MemoryResponse.from_memory(await memory.set_directives(project_id, body.directives))
