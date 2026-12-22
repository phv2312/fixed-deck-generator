from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass
class ProgramsUnavailableError(AppError):
    TEMPLATE = "this server has no sandbox, so it runs no program"
    STATUS_CODE = HTTPStatus.CONFLICT


@dataclass
class ProgramRunningError(AppError):
    TEMPLATE = "project {project_id} already has a program; programs cannot be nested"
    STATUS_CODE = HTTPStatus.CONFLICT
    project_id: str


@dataclass
class ProgramFailedError(AppError):
    TEMPLATE = "the program failed: {reason}"
    reason: str


@dataclass
class CallBoundError(AppError):
    TEMPLATE = "the program reached its bound of {bound} calls"
    bound: int
