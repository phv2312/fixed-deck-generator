from http import HTTPStatus
from typing import ClassVar

from decks.api.memory.openapi.examples import MemoryExamples
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.repos.exceptions import (
    KnowledgeLimitError,
    KnowledgeNotFoundError,
    ProjectNotFoundError,
)

OK = ExampleResponse(MemoryExamples.ONE).to_openapi()
NOT_FOUND = ErrorResponse(ProjectNotFoundError).to_openapi()


class MemoryResponses:
    READ: ClassVar[Responses] = {HTTPStatus.OK: OK, HTTPStatus.NOT_FOUND: NOT_FOUND}
    ADD: ClassVar[Responses] = {
        HTTPStatus.CREATED: OK,
        HTTPStatus.NOT_FOUND: NOT_FOUND,
        HTTPStatus.CONFLICT: ErrorResponse(KnowledgeLimitError).to_openapi(),
    }
    REMOVE: ClassVar[Responses] = {
        HTTPStatus.OK: OK,
        HTTPStatus.NOT_FOUND: ErrorResponse(
            ProjectNotFoundError, KnowledgeNotFoundError
        ).to_openapi(),
    }
