from fastapi import APIRouter

from decks.api.payloads import ProjectId
from decks.api.runs.deps import RunServiceDep
from decks.api.runs.openapi.descriptions import RunDocs
from decks.api.runs.openapi.responses import RunResponses
from decks.api.runs.payloads import RunResponse

router = APIRouter()


@router.get(
    "/{project_id}/run",
    summary=RunDocs.READ.summary,
    description=RunDocs.READ.description,
    response_model=RunResponse,
    responses=RunResponses.READ,
)
async def read_run(project_id: ProjectId, runs: RunServiceDep) -> RunResponse:
    return RunResponse.from_snapshot(await runs.read(project_id))


@router.post(
    "/{project_id}/run/cancel",
    summary=RunDocs.CANCEL.summary,
    description=RunDocs.CANCEL.description,
    response_model=RunResponse,
    responses=RunResponses.READ,
)
async def cancel_run(project_id: ProjectId, runs: RunServiceDep) -> RunResponse:
    return RunResponse.from_snapshot(await runs.cancel(project_id))
