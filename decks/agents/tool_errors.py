from typing import Protocol, runtime_checkable

import structlog
from pydantic import ValidationError

from decks.agents.exceptions import AgentsError
from decks.models.exceptions import ModelError
from decks.repos.exceptions import RepositoryError
from decks.slides.exceptions import SlidesError

GENERIC_TOOL_ERROR = "The tool failed because of an internal error."
logger = structlog.get_logger()


@runtime_checkable
class FailureLog(Protocol):
    """A run context that notes which tool calls failed."""

    def mark_failed(self, call_id: str) -> None: ...


def failure_text(error: Exception) -> str:
    """What the model reads about ``error``, so that it can correct the call.

    These errors come from the input of the model, so the model gets their message: an
    ``AgentsError``, a ``RepositoryError``, a ``ModelError``, a ``SlidesError``, and a
    ``ValidationError`` of the arguments or of a model that the tool builds (each message,
    without the input values). Any other error is logged, and the model gets a generic text,
    because its message can hold paths or other internal data.
    """
    if isinstance(error, AgentsError | RepositoryError | ModelError | SlidesError):
        return str(error)
    if isinstance(error, ValidationError):
        return validation_text(error)
    logger.error("tool_failed", error_type=type(error).__name__, exc_info=error)
    return GENERIC_TOOL_ERROR


def validation_text(error: ValidationError) -> str:
    parts = []
    for item in error.errors(include_input=False, include_url=False):
        location = ".".join(str(part) for part in item["loc"])
        parts.append(f"{location}: {item['msg']}" if location else item["msg"])
    return "; ".join(parts)
