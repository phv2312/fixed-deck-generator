import time
from dataclasses import dataclass, replace
from typing import Any

import structlog
from pydantic import ValidationError
from pydantic_ai import ModelRetry, RunContext, ToolFailed
from pydantic_ai.capabilities import (
    TRANSIENT_MODEL_ERRORS,
    AbstractCapability,
    RawToolArgs,
    ValidatedToolArgs,
    WrapModelRequestHandler,
    WrapToolExecuteHandler,
)
from pydantic_ai.exceptions import AgentRunError, UsageLimitExceeded
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    SystemPromptPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import ModelRequestContext
from pydantic_ai.run import AgentRunResult
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.usage import RequestUsage, RunUsage

from decks import limits
from decks.agents.context import ProjectContext
from decks.agents.exceptions import ModelRunError, ModelUnavailableError
from decks.agents.tool_errors import failure_text
from decks.agents.usage import RunTokens

ELIDED_NOTE = " …[cut]"
logger = structlog.get_logger()
# Claude Code gives no status for this, so Pydantic AI reports a server error that could pass.
NO_CLI = "Claude Code not found"


class RunFailure:
    """Say what a failed run is for the application."""

    @staticmethod
    def of(error: AgentRunError, usage: RunUsage) -> ModelRunError | ModelUnavailableError:
        if isinstance(error, TRANSIENT_MODEL_ERRORS) and NO_CLI not in str(error):
            return ModelUnavailableError(detail=str(error))
        limit = isinstance(error, UsageLimitExceeded)
        kind = "MaxTurnsExceeded" if limit else type(error).__name__
        return ModelRunError(kind=kind, detail=str(error) or kind, usage=RunTokens.of(usage))


@dataclass
class StepLogging(AbstractCapability[object]):
    """Log the model and tool steps of a run. No content, and nothing leaves the process."""

    async def wrap_model_request(
        self,
        ctx: RunContext[object],
        *,
        request_context: ModelRequestContext,
        handler: WrapModelRequestHandler,
    ) -> ModelResponse:
        started = time.monotonic()
        try:
            response = await handler(request_context)
        except Exception as error:
            self._log(ctx, "model", started, error=type(error).__name__)
            raise
        self._log(ctx, "model", started, usage=response.usage)
        return response

    async def wrap_tool_execute(
        self,
        ctx: RunContext[object],
        *,
        call: ToolCallPart,
        tool_def: ToolDefinition,
        args: ValidatedToolArgs,
        handler: WrapToolExecuteHandler,
    ) -> Any:  # noqa: ANN401
        started = time.monotonic()
        try:
            result = await handler(args)
        except Exception as error:
            cause = error.__cause__ or error  # ToolFailures wraps the error of the tool
            self._log(ctx, "tool", started, tool=call.tool_name, error=type(cause).__name__)
            raise
        self._log(ctx, "tool", started, tool=call.tool_name)
        return result

    async def on_tool_validate_error(
        self,
        ctx: RunContext[object],
        *,
        call: ToolCallPart,
        tool_def: ToolDefinition,
        args: RawToolArgs,
        error: ValidationError | ModelRetry,
    ) -> ValidatedToolArgs:
        # A call with rejected arguments runs no tool, so wrap_tool_execute does not see it.
        self._log(ctx, "tool", time.monotonic(), tool=call.tool_name, error=type(error).__name__)
        raise error

    def _log(
        self,
        ctx: RunContext[object],
        kind: str,
        started: float,
        *,
        tool: str | None = None,
        usage: RequestUsage | None = None,
        error: str | None = None,
    ) -> None:
        agent = ctx.agent.name if ctx.agent else None
        logger.info(
            "agent_step",
            trace_id=ctx.run_id,
            agent=agent,
            kind=kind,
            name=tool or agent,
            ms=round((time.monotonic() - started) * 1000),
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            error=error,
        )


@dataclass
class ToolFailures(AbstractCapability[ProjectContext]):
    """Tell the model why a tool failed, and keep a tool output small enough for the model."""

    max_output_chars: int = limits.CLAUDE_TOOL_OUTPUT_CHARS.value

    async def after_tool_execute(
        self,
        ctx: RunContext[ProjectContext],
        *,
        call: ToolCallPart,
        tool_def: ToolDefinition,
        args: ValidatedToolArgs,
        result: Any,  # noqa: ANN401
    ) -> Any:  # noqa: ANN401
        return self._capped(result) if isinstance(result, str) else result

    async def on_tool_execute_error(
        self,
        ctx: RunContext[ProjectContext],
        *,
        call: ToolCallPart,
        tool_def: ToolDefinition,
        args: ValidatedToolArgs,
        error: Exception,
    ) -> Any:  # noqa: ANN401
        # The model reads why, and can correct the call.
        raise ToolFailed(self._capped(failure_text(error))) from error

    def _capped(self, output: str) -> str:
        if len(output) <= self.max_output_chars:
            return output
        return output[: self.max_output_chars - len(ELIDED_NOTE)] + (ELIDED_NOTE)


@dataclass
class RunErrors(AbstractCapability[object]):
    """Raise the errors of the application, so that no caller knows those of Pydantic AI."""

    async def on_run_error(
        self, ctx: RunContext[object], *, error: BaseException
    ) -> AgentRunResult[Any]:
        if isinstance(error, AgentRunError):
            raise RunFailure.of(error, ctx.usage) from error
        raise error


@dataclass
class TrimOldOutputs(AbstractCapability[ProjectContext]):
    """Shorten the tool outputs of earlier turns in what the model gets, not in what is stored."""

    max_chars: int = limits.OLD_TOOL_OUTPUT_CHARS.value

    async def process_history(
        self, ctx: RunContext[ProjectContext], messages: list[ModelMessage]
    ) -> list[ModelMessage]:
        # A turn starts with a message of the user, or with a system message.
        starts = [
            index
            for index, message in enumerate(messages)
            if any(isinstance(p, UserPromptPart | SystemPromptPart) for p in message.parts)
        ]
        current = starts[-1] if starts else 0
        return [self._shortened(m) for m in messages[:current]] + messages[current:]

    def _shortened(self, message: ModelMessage) -> ModelMessage:
        if not isinstance(message, ModelRequest):
            return message
        parts = [
            replace(p, content=p.content[: self.max_chars] + ELIDED_NOTE)
            if isinstance(p, ToolReturnPart)
            and isinstance(p.content, str)
            and len(p.content) > self.max_chars
            else p
            for p in message.parts
        ]
        return replace(message, parts=parts)


# They hold nothing of a run, so all agents and runs share them.
# An agent without tools gives one answer.
ANSWER_CAPABILITIES: tuple[AbstractCapability[object], ...] = (StepLogging(), RunErrors())

# An agent with tools runs a chat turn.
TURN_CAPABILITIES: tuple[AbstractCapability[ProjectContext], ...] = (
    *ANSWER_CAPABILITIES,
    ToolFailures(),
    TrimOldOutputs(),
)
