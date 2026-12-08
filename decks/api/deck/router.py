from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from fastapi.responses import HTMLResponse

from decks.api.deck.deps import DeckServiceDep
from decks.api.deck.openapi.descriptions import DeckDocs
from decks.api.deck.openapi.responses import DeckResponses
from decks.api.deck.payloads import (
    DeckResponse,
    EditResponse,
    ElementAiEdit,
    ElementCreate,
    ElementDuplicate,
    ElementId,
    ElementOrder,
    ElementUpdate,
    SlideCreate,
    SlideCreatedResponse,
    SlideId,
    SlideIndex,
    SlidesResponse,
)
from decks.api.deps import ProjectLock
from decks.api.etags import CACHE_CONTROL, ETags
from decks.api.projects.payloads import ProjectId

router = APIRouter()


DECK = "/{project_id}/deck"
ELEMENTS = DECK + "/slides/{index}/elements"
ElementPath = ELEMENTS + "/{element_id}"


@router.get(
    DECK,
    summary=DeckDocs.READ.summary,
    description=DeckDocs.READ.description,
    response_model=DeckResponse,
    responses=DeckResponses.READ,
)
async def read_deck(project_id: ProjectId, decks: DeckServiceDep) -> DeckResponse:
    """Return the deck."""
    return DeckResponse.from_info(await decks.get(project_id))


@router.get(
    DECK + "/slides/{index}/html",
    summary=DeckDocs.SLIDE_HTML.summary,
    description=DeckDocs.SLIDE_HTML.description,
    response_class=HTMLResponse,
    responses=DeckResponses.SLIDE_HTML,
)
async def read_slide_html(
    project_id: ProjectId,
    index: SlideIndex,
    decks: DeckServiceDep,
    if_none_match: Annotated[str | None, Header()] = None,
) -> Response:
    """Return one slide as an HTML page, or 304 when the client has this revision."""
    page = await decks.slide_html(project_id, index, ETags.revision_of(if_none_match))
    headers = {"ETag": ETags.header_of(page.revision), "Cache-Control": CACHE_CONTROL}
    if page.html is None:
        return Response(status_code=304, headers=headers)
    return HTMLResponse(page.html, headers=headers)


@router.post(
    DECK + "/slides",
    status_code=201,
    summary=DeckDocs.ADD_SLIDE.summary,
    description=DeckDocs.ADD_SLIDE.description,
    response_model=SlideCreatedResponse,
    responses=DeckResponses.ADD_SLIDE,
    dependencies=[ProjectLock],
)
async def add_slide(
    project_id: ProjectId, body: SlideCreate, decks: DeckServiceDep
) -> SlideCreatedResponse:
    """Add a slide from a template."""
    result = await decks.add_slide(project_id, body.to_new_slide(), body.base_revision)
    return SlideCreatedResponse.from_result(result)


@router.delete(
    DECK + "/slides/{slide_id}",
    summary=DeckDocs.REMOVE_SLIDE.summary,
    description=DeckDocs.REMOVE_SLIDE.description,
    response_model=SlidesResponse,
    responses=DeckResponses.REMOVE_SLIDE,
    dependencies=[ProjectLock],
)
async def delete_slide(
    project_id: ProjectId,
    slide_id: SlideId,
    decks: DeckServiceDep,
    base_revision: Annotated[
        int | None, Query(description="The deck revision that the client saw.")
    ] = None,
) -> SlidesResponse:
    """Delete one slide."""
    return SlidesResponse.from_result(await decks.remove_slide(project_id, slide_id, base_revision))


@router.post(
    ELEMENTS,
    status_code=201,
    summary=DeckDocs.CREATE.summary,
    description=DeckDocs.CREATE.description,
    response_model=EditResponse,
    responses=DeckResponses.CREATE,
    dependencies=[ProjectLock],
)
async def add_element(
    project_id: ProjectId, index: SlideIndex, body: ElementCreate, decks: DeckServiceDep
) -> EditResponse:
    """Add one element."""
    result = await decks.add_element(project_id, index, body.kind, body.props, body.base_revision)
    return EditResponse.from_result(result)


@router.patch(
    ElementPath,
    summary=DeckDocs.UPDATE.summary,
    description=DeckDocs.UPDATE.description,
    response_model=EditResponse,
    responses=DeckResponses.EDIT,
    dependencies=[ProjectLock],
)
async def update_element(
    project_id: ProjectId,
    index: SlideIndex,
    element_id: ElementId,
    body: ElementUpdate,
    decks: DeckServiceDep,
) -> EditResponse:
    """Change one element."""
    result = await decks.update_element(
        project_id, index, element_id, body.changes, body.base_revision
    )
    return EditResponse.from_result(result)


@router.delete(
    ElementPath,
    summary=DeckDocs.DELETE.summary,
    description=DeckDocs.DELETE.description,
    response_model=EditResponse,
    responses=DeckResponses.EDIT,
    dependencies=[ProjectLock],
)
async def delete_element(
    project_id: ProjectId,
    index: SlideIndex,
    element_id: ElementId,
    decks: DeckServiceDep,
    base_revision: Annotated[
        int | None, Query(description="The deck revision that the client saw.")
    ] = None,
) -> EditResponse:
    """Delete one element."""
    result = await decks.delete_element(project_id, index, element_id, base_revision)
    return EditResponse.from_result(result)


@router.post(
    ElementPath + "/duplicate",
    status_code=201,
    summary=DeckDocs.DUPLICATE.summary,
    description=DeckDocs.DUPLICATE.description,
    response_model=EditResponse,
    responses=DeckResponses.CREATE,
    dependencies=[ProjectLock],
)
async def duplicate_element(
    project_id: ProjectId,
    index: SlideIndex,
    element_id: ElementId,
    body: ElementDuplicate,
    decks: DeckServiceDep,
) -> EditResponse:
    """Duplicate one element."""
    result = await decks.duplicate_element(project_id, index, element_id, body.base_revision)
    return EditResponse.from_result(result)


@router.post(
    ElementPath + "/order",
    summary=DeckDocs.ORDER.summary,
    description=DeckDocs.ORDER.description,
    response_model=EditResponse,
    responses=DeckResponses.EDIT,
    dependencies=[ProjectLock],
)
async def reorder_element(
    project_id: ProjectId,
    index: SlideIndex,
    element_id: ElementId,
    body: ElementOrder,
    decks: DeckServiceDep,
) -> EditResponse:
    """Change the stacking order of one element."""
    result = await decks.reorder_element(
        project_id, index, element_id, body.move, body.base_revision
    )
    return EditResponse.from_result(result)


@router.post(
    ElementPath + "/ai-edit",
    summary=DeckDocs.AI_EDIT.summary,
    description=DeckDocs.AI_EDIT.description,
    response_model=EditResponse,
    responses=DeckResponses.AI_EDIT,
    dependencies=[ProjectLock],
)
async def ai_edit_element(
    project_id: ProjectId,
    index: SlideIndex,
    element_id: ElementId,
    body: ElementAiEdit,
    decks: DeckServiceDep,
) -> EditResponse:
    """Change the content of one element with an instruction."""
    result = await decks.ai_edit(
        project_id, index, element_id, body.instruction, body.base_revision
    )
    return EditResponse.from_result(result)
