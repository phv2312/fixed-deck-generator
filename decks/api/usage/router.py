from fastapi import APIRouter

from decks.api.deps import ProjectLock
from decks.api.projects.payloads import ProjectId
from decks.api.usage.deps import UsageServiceDep
from decks.api.usage.openapi.descriptions import UsageDocs
from decks.api.usage.openapi.responses import UsageResponses
from decks.api.usage.payloads import BudgetUpdate, UsageResponse

router = APIRouter()


@router.get(
    "/{project_id}/usage",
    summary=UsageDocs.READ.summary,
    description=UsageDocs.READ.description,
    response_model=UsageResponse,
    responses=UsageResponses.READ,
)
async def read_usage(project_id: ProjectId, usage: UsageServiceDep) -> UsageResponse:
    return UsageResponse.from_usage(await usage.get(project_id))


@router.put(
    "/{project_id}/usage/budget",
    summary=UsageDocs.UPDATE_BUDGET.summary,
    description=UsageDocs.UPDATE_BUDGET.description,
    response_model=UsageResponse,
    responses=UsageResponses.UPDATE_BUDGET,
    dependencies=[ProjectLock],
)
async def update_budget(
    project_id: ProjectId, body: BudgetUpdate, usage: UsageServiceDep
) -> UsageResponse:
    return UsageResponse.from_usage(await usage.set_budget(project_id, body.budget))
