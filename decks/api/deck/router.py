from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from fastapi.responses import HTMLResponse

from decks.api.deck.deps import DeckServiceDep
from decks.api.deck.openapi.descriptions import DeckDocs
from decks.api.deck.openapi.responses import DeckResponses
from decks.api.deck.payloads import (
    BaseRevision,
    DeckResponse,
    ElementAiEdit,
    ElementAiEditResponse,
    SlideAdd,
    SlideIndex,
    SlideMove,
    SlidePreviewBody,
    SlideSave,
)
from decks.api.deps import ProjectLock
from decks.api.etags import CACHE_CONTROL, ETags
from decks.api.projects.payloads import ProjectId

router = APIRouter()

DECK = "/{project_id}/deck"
SLIDES = DECK + "/slides"
SLIDE = SLIDES + "/{index}"


@router.get(
    DECK,
    summary=DeckDocs.READ.summary,
    description=DeckDocs.READ.description,
    response_model=DeckResponse,
    responses=DeckResponses.READ,
)
async def read_deck(project_id: ProjectId, decks: DeckServiceDep) -> DeckResponse:
    return DeckResponse.from_deck(await decks.get(project_id))


@router.get(
    SLIDE + "/html",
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
    page = await decks.slide_page(project_id, index, ETags.revision_of(if_none_match))
    headers = {"ETag": ETags.header_of(page.etag), "Cache-Control": CACHE_CONTROL}
    if page.html is None:
        return Response(status_code=304, headers=headers)
    return HTMLResponse(page.html, headers=headers)


@router.post(
    SLIDES + "/preview",
    summary=DeckDocs.PREVIEW.summary,
    description=DeckDocs.PREVIEW.description,
    response_class=HTMLResponse,
    responses=DeckResponses.PREVIEW,
)
async def preview_slide(
    project_id: ProjectId, body: SlidePreviewBody, decks: DeckServiceDep
) -> HTMLResponse:
    return HTMLResponse(await decks.preview_page(project_id, body.html, body.number))


@router.put(
    SLIDE,
    summary=DeckDocs.SAVE.summary,
    description=DeckDocs.SAVE.description,
    response_model=DeckResponse,
    responses=DeckResponses.SAVE,
    dependencies=[ProjectLock],
)
async def save_slide(
    project_id: ProjectId, index: SlideIndex, body: SlideSave, decks: DeckServiceDep
) -> DeckResponse:
    deck = await decks.save_slide(project_id, index, body.html, body.base_revision)
    return DeckResponse.from_deck(deck)


@router.post(
    SLIDES,
    summary=DeckDocs.ADD.summary,
    description=DeckDocs.ADD.description,
    response_model=DeckResponse,
    responses=DeckResponses.ADD,
    dependencies=[ProjectLock],
)
async def add_slide(project_id: ProjectId, body: SlideAdd, decks: DeckServiceDep) -> DeckResponse:
    deck = await decks.add_slide(
        project_id, body.mode, body.index, body.instruction, body.base_revision
    )
    return DeckResponse.from_deck(deck)


@router.delete(
    SLIDE,
    summary=DeckDocs.REMOVE.summary,
    description=DeckDocs.REMOVE.description,
    response_model=DeckResponse,
    responses=DeckResponses.REMOVE,
    dependencies=[ProjectLock],
)
async def delete_slide(
    project_id: ProjectId,
    index: SlideIndex,
    base_revision: Annotated[BaseRevision, Query()],
    decks: DeckServiceDep,
) -> DeckResponse:
    return DeckResponse.from_deck(await decks.remove_slide(project_id, index, base_revision))


@router.post(
    SLIDE + "/move",
    summary=DeckDocs.MOVE.summary,
    description=DeckDocs.MOVE.description,
    response_model=DeckResponse,
    responses=DeckResponses.MOVE,
    dependencies=[ProjectLock],
)
async def move_slide(
    project_id: ProjectId, index: SlideIndex, body: SlideMove, decks: DeckServiceDep
) -> DeckResponse:
    deck = await decks.move_slide(project_id, index, body.to, body.base_revision)
    return DeckResponse.from_deck(deck)


@router.post(
    SLIDE + "/ai-edit",
    summary=DeckDocs.AI_EDIT.summary,
    description=DeckDocs.AI_EDIT.description,
    response_model=ElementAiEditResponse,
    responses=DeckResponses.AI_EDIT,
    dependencies=[ProjectLock],
)
async def ai_edit_element(
    project_id: ProjectId, index: SlideIndex, body: ElementAiEdit, decks: DeckServiceDep
) -> ElementAiEditResponse:
    outer = await decks.ai_edit(project_id, index, body.outer_html, body.instruction)
    return ElementAiEditResponse(outer_html=outer)
