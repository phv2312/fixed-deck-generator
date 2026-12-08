from http import HTTPStatus
from typing import Final

from decks.api.openapi import EmptyResponse, ErrorResponse, ExampleResponse, Responses
from decks.api.templates.openapi.examples import TemplateExamples
from decks.builders.exceptions import TemplateNotFoundError


class TemplateResponses:
    """Documented responses of the template endpoints."""

    LIST: Final[Responses] = {
        HTTPStatus.OK: ExampleResponse(TemplateExamples.LIST).to_openapi(),
    }
    HTML: Final[Responses] = {
        HTTPStatus.OK: {"description": "The slide page", "content": {"text/html": {}}},
        HTTPStatus.NOT_MODIFIED: EmptyResponse("The client has this page").to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(TemplateNotFoundError).to_openapi(),
    }
