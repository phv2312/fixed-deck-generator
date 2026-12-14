from http import HTTPStatus
from typing import ClassVar

from decks.agents.exceptions import TurnInProgressError
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.api.usage.openapi.examples import UsageExamples
from decks.repos.exceptions import ProjectNotFoundError


class UsageResponses:
    READ: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(UsageExamples.ONE).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
    }
    UPDATE_BUDGET: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(UsageExamples.ONE).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(TurnInProgressError).to_openapi(),
    }
