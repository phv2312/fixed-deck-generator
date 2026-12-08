from http import HTTPStatus
from typing import Final

from decks.agents.exceptions import TurnInProgressError
from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.api.uploads.exceptions import (
    UnsupportedMediaError,
    UploadLimitError,
    UploadNotFoundError,
    UploadTooLargeError,
)
from decks.api.uploads.openapi.examples import UploadExamples
from decks.repos.exceptions import ProjectNotFoundError


class UploadResponses:
    CREATE: Final[Responses] = {
        HTTPStatus.CREATED: ExampleResponse(UploadExamples.ONE).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(TurnInProgressError, UploadLimitError).to_openapi(),
        HTTPStatus.REQUEST_ENTITY_TOO_LARGE: ErrorResponse(UploadTooLargeError).to_openapi(),
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorResponse(UnsupportedMediaError).to_openapi(),
    }
    LIST: Final[Responses] = {
        HTTPStatus.OK: ExampleResponse(UploadExamples.LIST).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
    }
    CONTENT: Final[Responses] = {
        HTTPStatus.OK: {
            "description": "The picture",
            "content": {"image/png": {}, "image/jpeg": {}},
        },
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError, UploadNotFoundError).to_openapi(),
    }
