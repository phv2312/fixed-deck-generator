from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class ChatApiError(AppError):
    pass


@dataclass(eq=False)
class ToolCallNotFoundError(ChatApiError):
    TEMPLATE = "project {project_id} has no tool call {call_id}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    project_id: str
    call_id: str


@dataclass(eq=False)
class ToolFieldNotFoundError(ChatApiError):
    TEMPLATE = "tool call {call_id} has no field {key}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    call_id: str
    key: str
