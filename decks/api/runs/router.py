from fastapi import APIRouter

from decks.api.deps import ProjectLock
from decks.api.projects.payloads import ProjectId
from decks.api.runs.deps import DeckJobsDep
from decks.api.runs.openapi.descriptions import RunDocs
from decks.api.runs.openapi.responses import RunResponses
from decks.api.runs.payloads import RunResponse

router = APIRouter()


@router.get(
    "/{project_id}/run",
    summary=RunDocs.READ.summary,
    description=RunDocs.READ.description,
    response_model=RunResponse | None,
    responses=RunResponses.READ,
)
async def read_run(project_id: ProjectId, jobs: DeckJobsDep) -> RunResponse | None:
    return RunResponse.from_run(await jobs.latest(project_id))


@router.post(
    "/{project_id}/run/cancel",
    summary=RunDocs.CANCEL.summary,
    description=RunDocs.CANCEL.description,
    response_model=RunResponse | None,
    responses=RunResponses.READ,
)
async def cancel_run(project_id: ProjectId, jobs: DeckJobsDep) -> RunResponse | None:
    return RunResponse.from_run(await jobs.cancel(project_id))


@router.post(
    "/{project_id}/run/retry",
    summary=RunDocs.RETRY.summary,
    description=RunDocs.RETRY.description,
    response_model=RunResponse | None,
    responses=RunResponses.RETRY,
    dependencies=[ProjectLock],
)
async def retry_run(project_id: ProjectId, jobs: DeckJobsDep) -> RunResponse | None:
    return RunResponse.from_run(await jobs.retry(project_id))
