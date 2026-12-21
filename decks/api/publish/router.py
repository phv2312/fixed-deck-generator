from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from decks.api.deps import ProjectLock
from decks.api.projects.payloads import ProjectId
from decks.api.publish.deps import PublishServiceDep
from decks.api.publish.openapi.descriptions import PublishDocs
from decks.api.publish.openapi.responses import PublishResponses
from decks.api.publish.payloads import HoldsResponse, PublicationResponse, PublishCreate

router = APIRouter()


@router.get(
    "/{project_id}/holds",
    summary=PublishDocs.HOLDS.summary,
    description=PublishDocs.HOLDS.description,
    response_model=HoldsResponse,
    responses=PublishResponses.HOLDS,
)
async def read_holds(project_id: ProjectId, publisher: PublishServiceDep) -> HoldsResponse:
    return HoldsResponse.from_readiness(await publisher.readiness(project_id))


@router.post(
    "/{project_id}/holds/{hold_id}/override",
    summary=PublishDocs.OVERRIDE.summary,
    description=PublishDocs.OVERRIDE.description,
    response_model=HoldsResponse,
    responses=PublishResponses.OVERRIDE,
)
async def override_hold(
    project_id: ProjectId, hold_id: str, publisher: PublishServiceDep
) -> HoldsResponse:
    return HoldsResponse.from_readiness(await publisher.override(project_id, hold_id))


@router.post(
    "/{project_id}/review",
    summary=PublishDocs.REVIEW.summary,
    description=PublishDocs.REVIEW.description,
    response_model=HoldsResponse,
    responses=PublishResponses.REVIEW,
    dependencies=[ProjectLock],
)
async def review_deck(project_id: ProjectId, publisher: PublishServiceDep) -> HoldsResponse:
    return HoldsResponse.from_readiness(await publisher.review(project_id))


@router.post(
    "/{project_id}/publish",
    summary=PublishDocs.PUBLISH.summary,
    description=PublishDocs.PUBLISH.description,
    response_model=PublicationResponse,
    responses=PublishResponses.PUBLISH,
    dependencies=[ProjectLock],
)
async def publish_deck(
    project_id: ProjectId, body: PublishCreate, publisher: PublishServiceDep
) -> PublicationResponse:
    publication = await publisher.publish(project_id, body.revision)
    return PublicationResponse.from_publication(publication)


@router.get(
    "/{project_id}/publication",
    summary=PublishDocs.PUBLICATION.summary,
    description=PublishDocs.PUBLICATION.description,
    response_model=PublicationResponse | None,
    responses=PublishResponses.PUBLICATION,
)
async def read_publication(
    project_id: ProjectId, publisher: PublishServiceDep
) -> PublicationResponse | None:
    publication = await publisher.publication(project_id)
    return PublicationResponse.from_publication(publication) if publication else None


@router.get(
    "/{project_id}/publication/html",
    summary=PublishDocs.PAGE.summary,
    description=PublishDocs.PAGE.description,
    response_class=HTMLResponse,
    responses=PublishResponses.PAGE,
)
async def read_published_page(
    project_id: ProjectId,
    publisher: PublishServiceDep,
    *,
    download: Annotated[bool, Query(description="Save the page as a file.")] = False,
) -> HTMLResponse:
    # The slides are untrusted HTML on the origin of the API: the browser gives the page no rights.
    headers = {"Content-Security-Policy": "sandbox"}
    if download:
        headers["Content-Disposition"] = 'attachment; filename="deck.html"'
    return HTMLResponse(await publisher.published_page(project_id), headers=headers)
