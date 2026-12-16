from http import HTTPStatus
from typing import ClassVar

from decks.agents.exceptions import (
    DeckNotReadyError,
    ElementEditFailedError,
    LastSlideError,
    TurnInProgressError,
)
from decks.api.deck.exceptions import (
    SlideIndexNotFoundError,
    StaleDeckRevisionError,
)
from decks.api.deck.openapi.examples import DeckExamples
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.repos.exceptions import (
    DeckMissingError,
    ProjectNotFoundError,
    TokenBudgetExceededError,
)
from decks.slides.exceptions import SlideParseError

NOT_FOUND = ErrorResponse(
    ProjectNotFoundError, DeckMissingError, SlideIndexNotFoundError
).to_openapi()


class DeckResponses:
    READ: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.DECK).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError, DeckMissingError).to_openapi(),
    }
    SLIDE_HTML: ClassVar[Responses] = {
        HTTPStatus.OK: {
            "description": "HTML page of the slide",
            "content": {"text/html": {"example": "<!DOCTYPE html><html>…</html>"}},
        },
        HTTPStatus.NOT_MODIFIED: {"description": "The client already has this page"},
        HTTPStatus.NOT_FOUND: NOT_FOUND,
    }
    PREVIEW: ClassVar[Responses] = {
        HTTPStatus.OK: {
            "description": "HTML page of the slide",
            "content": {"text/html": {"example": "<!DOCTYPE html><html>…</html>"}},
        },
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorResponse(SlideParseError).to_openapi(),
    }
    SAVE: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.DECK).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, TurnInProgressError
        ).to_openapi(),
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorResponse(SlideParseError).to_openapi(),
    }
    ADD: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.DECK).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError,
            TurnInProgressError,
            DeckNotReadyError,
            TokenBudgetExceededError,
        ).to_openapi(),
    }
    REMOVE: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.DECK).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, TurnInProgressError, DeckNotReadyError, LastSlideError
        ).to_openapi(),
    }
    MOVE: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.DECK).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, TurnInProgressError, DeckNotReadyError
        ).to_openapi(),
    }
    AI_EDIT: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.AI_EDIT).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            TurnInProgressError, TokenBudgetExceededError
        ).to_openapi(),
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorResponse(ElementEditFailedError).to_openapi(),
    }
