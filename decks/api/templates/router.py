import hashlib
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from fastapi.responses import HTMLResponse

from decks.api.etags import CACHE_CONTROL, ETags
from decks.api.payloads import PageResponse
from decks.api.templates.deps import TemplateServiceDep
from decks.api.templates.openapi.descriptions import TemplateDocs
from decks.api.templates.openapi.responses import TemplateResponses
from decks.api.templates.payloads import TemplateId, TemplateQuery, TemplateResponse
from decks.models.theme import DEFAULT_THEME, ThemeName

router = APIRouter()


@router.get(
    "",
    summary=TemplateDocs.LIST.summary,
    description=TemplateDocs.LIST.description,
    response_model=PageResponse[TemplateResponse],
    responses=TemplateResponses.LIST,
)
async def list_templates(
    query: Annotated[TemplateQuery, Query()], templates: TemplateServiceDep
) -> PageResponse[TemplateResponse]:
    """Return one page of templates."""
    items, total = templates.page(
        family=query.family, q=query.q, limit=query.limit, offset=query.offset
    )
    return PageResponse(items=[TemplateResponse.from_template(t) for t in items], total=total)


@router.get(
    "/{template_id}/html",
    summary=TemplateDocs.HTML.summary,
    description=TemplateDocs.HTML.description,
    response_class=HTMLResponse,
    responses=TemplateResponses.HTML,
)
async def read_template_html(
    template_id: TemplateId,
    templates: TemplateServiceDep,
    theme: Annotated[ThemeName, Query(description="Theme of the preview.")] = DEFAULT_THEME,
    if_none_match: Annotated[str | None, Header()] = None,
) -> Response:
    """Return the preview page, or 304 when the client has it."""
    html = await templates.html(template_id, theme)
    revision = hashlib.sha256(html.encode()).hexdigest()[:16]
    headers = {"ETag": ETags.header_of(revision), "Cache-Control": CACHE_CONTROL}
    if ETags.revision_of(if_none_match) == revision:
        return Response(status_code=304, headers=headers)
    return HTMLResponse(html, headers=headers)
