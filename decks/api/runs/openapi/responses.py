from http import HTTPStatus
from typing import ClassVar

from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.api.runs.openapi.examples import RunExamples
from decks.repos.exceptions import ProjectNotFoundError


class RunResponses:
    READ: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(RunExamples.ONE).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
    }
