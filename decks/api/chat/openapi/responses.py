from http import HTTPStatus
from typing import ClassVar

from decks.agents.exceptions import TurnInProgressError
from decks.api.chat.openapi.examples import ChatExamples
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses, StreamExample
from decks.repos.exceptions import ProjectNotFoundError, TokenBudgetExceededError


class ChatResponses:
    SEND: ClassVar[Responses] = {
        HTTPStatus.OK: StreamExample(ChatExamples.STREAM, description="Event stream").to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(
            TurnInProgressError, TokenBudgetExceededError
        ).to_openapi(),
    }
    HISTORY: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(ChatExamples.HISTORY).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
    }
