from http import HTTPStatus
from typing import ClassVar

from decks.agents.exceptions import (
    DeckNotReadyError,
    ElementEditFailedError,
    ElementNotEditableError,
    LastSlideError,
    TurnInProgressError,
)
from decks.api.deck.exceptions import (
    ElementIdNotFoundError,
    InvalidElementChangeError,
    SlideIndexNotFoundError,
    StaleDeckRevisionError,
)
from decks.api.deck.openapi.examples import DeckExamples
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.builders.exceptions import TemplateNotFoundError
from decks.repos.exceptions import (
    DeckMissingError,
    ProjectNotFoundError,
    SlideNotFoundError,
    TokenBudgetExceededError,
)

NOT_FOUND = ErrorResponse(
    ProjectNotFoundError, DeckMissingError, SlideIndexNotFoundError, ElementIdNotFoundError
).to_openapi()
UNPROCESSABLE = ErrorResponse(InvalidElementChangeError).to_openapi()
EDIT_CONFLICT = ErrorResponse(StaleDeckRevisionError, TurnInProgressError).to_openapi()


class DeckResponses:
    READ: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.DECK).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError, DeckMissingError).to_openapi(),
    }
    EDIT: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.EDIT).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: EDIT_CONFLICT,
        HTTPStatus.UNPROCESSABLE_ENTITY: UNPROCESSABLE,
    }
    AI_EDIT: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.EDIT).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, TurnInProgressError, TokenBudgetExceededError
        ).to_openapi(),
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorResponse(
            ElementNotEditableError, ElementEditFailedError
        ).to_openapi(),
    }
    ADD_SLIDE: ClassVar[Responses] = {
        HTTPStatus.CREATED: ExampleResponse(DeckExamples.SLIDE_CREATED).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(
            ProjectNotFoundError, DeckMissingError, SlideNotFoundError, TemplateNotFoundError
        ).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, TurnInProgressError, DeckNotReadyError
        ).to_openapi(),
    }
    REMOVE_SLIDE: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(DeckExamples.SLIDES).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(
            ProjectNotFoundError, DeckMissingError, SlideNotFoundError
        ).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, TurnInProgressError, DeckNotReadyError, LastSlideError
        ).to_openapi(),
    }
    CREATE: ClassVar[Responses] = {
        HTTPStatus.CREATED: ExampleResponse(DeckExamples.EDIT).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: EDIT_CONFLICT,
        HTTPStatus.UNPROCESSABLE_ENTITY: UNPROCESSABLE,
    }
    SLIDE_HTML: ClassVar[Responses] = {
        HTTPStatus.OK: {
            "description": "HTML page of the slide",
            "content": {"text/html": {"example": "<!doctype html><html>…</html>"}},
        },
        HTTPStatus.NOT_MODIFIED: {
            "description": "The client already has this revision of the slide"
        },
        HTTPStatus.NOT_FOUND: ErrorResponse(
            ProjectNotFoundError, DeckMissingError, SlideIndexNotFoundError
        ).to_openapi(),
    }
