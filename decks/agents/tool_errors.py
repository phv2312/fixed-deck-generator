from typing import Any, Protocol, runtime_checkable

import structlog
from agents import ModelBehaviorError, RunContextWrapper
from agents.tool_context import ToolContext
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


def tool_error(ctx: RunContextWrapper[Any], error: Exception) -> str:
    """Tell the model why a tool call failed, so that it can correct the call.

    Use it as ``failure_error_function``. These errors come from the input of the model, so the
    model gets their message: an ``AgentsError``, a
    ``RepositoryError``, a ``ModelError``, a ``ValidationError`` of a
    model that the tool builds (each message, without the input values), and the SDK error for
    arguments that are not valid. Any other error is logged, and the model gets a generic text,
    because its message can hold paths or other internal data.
    """
    if isinstance(ctx, ToolContext) and isinstance(ctx.context, FailureLog):
        ctx.context.mark_failed(ctx.tool_call_id)
    if isinstance(error, ModelBehaviorError):
        return str(error)
    return failure_text(error)


def failure_text(error: Exception) -> str:
    """What the model reads about ``error``. See ``tool_error``."""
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
