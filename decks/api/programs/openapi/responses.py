from http import HTTPStatus
from pathlib import Path
from typing import ClassVar

from decks.api.openapi import ErrorResponse, ExampleResponse, Responses
from decks.api.programs.payloads import ProgramResponse
from decks.programs.exceptions import ProgramRunningError, ProgramsUnavailableError
from decks.repos.exceptions import ProjectNotFoundError, TokenBudgetExceededError

EXAMPLE = ProgramResponse.model_validate_json(
    (Path(__file__).parent / "examples" / "program.json").read_text()
)


class ProgramResponses:
    READ: ClassVar[Responses] = {
        HTTPStatus.OK: ExampleResponse(EXAMPLE).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
    }
    START: ClassVar[Responses] = {
        HTTPStatus.CREATED: ExampleResponse(EXAMPLE).to_openapi(),
        HTTPStatus.NOT_FOUND: ErrorResponse(ProjectNotFoundError).to_openapi(),
        HTTPStatus.CONFLICT: ErrorResponse(
            ProgramRunningError, ProgramsUnavailableError, TokenBudgetExceededError
        ).to_openapi(),
    }
