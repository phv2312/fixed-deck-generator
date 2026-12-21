from http import HTTPStatus
from typing import ClassVar

from decks.agents.exceptions import TurnInProgressError
from decks.api.deck.exceptions import StaleDeckRevisionError
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.api.publish.exceptions import (
    HoldFixedError,
    HoldNotFoundError,
    PublicationMissingError,
    PublishHeldError,
)
from decks.api.publish.openapi.examples import PublishExamples
from decks.repos.exceptions import (
    DeckMissingError,
    ProjectNotFoundError,
    TokenBudgetExceededError,
)

NOT_FOUND = ErrorResponse(ProjectNotFoundError, DeckMissingError).to_openapi()
HOLDS_OK = ExampleResponse(PublishExamples.HOLDS).to_openapi()


class PublishResponses:
    HOLDS: ClassVar[Responses] = {HTTPStatus.OK: HOLDS_OK, HTTPStatus.NOT_FOUND: NOT_FOUND}
    OVERRIDE: ClassVar[Responses] = {
        HTTPStatus.OK: HOLDS_OK,
        HTTPStatus.NOT_FOUND: ErrorResponse(
            ProjectNotFoundError, DeckMissingError, HoldNotFoundError
        ).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(HoldFixedError).to_openapi(),
    }
    REVIEW: ClassVar[Responses] = {
        HTTPStatus.OK: HOLDS_OK,
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            TokenBudgetExceededError, TurnInProgressError
        ).to_openapi(),
    }
    PUBLISH: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(PublishExamples.PUBLICATION).to_openapi(),
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(
            StaleDeckRevisionError, PublishHeldError, TurnInProgressError
        ).to_openapi(),
    }
    PUBLICATION: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(PublishExamples.PUBLICATION).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
    }
    PAGE: ClassVar[Responses] = {
        HTTPStatus.OK: {
            "description": "The published page",
            "content": {"text/html": {"example": "<!DOCTYPE html><html>…</html>"}},
        },
        HTTPStatus.NOT_FOUND: ErrorResponse(
            ProjectNotFoundError, PublicationMissingError
        ).to_openapi(),
    }
