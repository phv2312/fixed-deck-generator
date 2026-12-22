from fastapi import APIRouter

from decks.api.programs.deps import ProgramsDep
from decks.api.programs.openapi.descriptions import ProgramDocs
from decks.api.programs.openapi.responses import ProgramResponses
from decks.api.programs.payloads import ProgramCreate, ProgramResponse
from decks.api.projects.payloads import ProjectId

router = APIRouter()


@router.get(
    "/{project_id}/program",
    summary=ProgramDocs.READ.summary,
    description=ProgramDocs.READ.description,
    response_model=ProgramResponse | None,
    responses=ProgramResponses.READ,
)
async def read_program(project_id: ProjectId, programs: ProgramsDep) -> ProgramResponse | None:
    return ProgramResponse.from_program(await programs.latest(project_id))


@router.post(
    "/{project_id}/program",
    status_code=201,
    summary=ProgramDocs.START.summary,
    description=ProgramDocs.START.description,
    response_model=ProgramResponse,
    responses=ProgramResponses.START,
)
async def start_program(
    project_id: ProjectId, body: ProgramCreate, programs: ProgramsDep
) -> ProgramResponse | None:
    return ProgramResponse.from_program(await programs.start(project_id, body.goal))


@router.post(
    "/{project_id}/program/cancel",
    summary=ProgramDocs.CANCEL.summary,
    description=ProgramDocs.CANCEL.description,
    response_model=ProgramResponse | None,
    responses=ProgramResponses.READ,
)
async def cancel_program(project_id: ProjectId, programs: ProgramsDep) -> ProgramResponse | None:
    return ProgramResponse.from_program(await programs.cancel(project_id))
