import asyncio
import json
import os
import tempfile
import time
from collections.abc import AsyncIterable, AsyncIterator
from typing import Any, Self
from uuid import uuid4

import anthropic
import httpx2
import openai
import structlog
from openai.lib._pydantic import to_strict_json_schema
from pydantic import BaseModel
from pydantic_ai import Agent, NativeOutput, RunContext, UsageLimits
from pydantic_ai import Tool as PydanticTool
from pydantic_ai.exceptions import AgentRunError, ModelAPIError, ModelHTTPError, UsageLimitExceeded
from pydantic_ai.messages import (
    AgentStreamEvent,
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.models.claude_agent import ClaudeAgentModel
from pydantic_ai.models.openai import (
    OpenAIChatModel,
    OpenAIChatModelSettings,
    OpenAIResponsesModel,
)
from pydantic_ai.providers.claude_agent import ClaudeAgentProvider
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import RequestUsage, RunUsage

from decks import limits
from decks.agents.engine.contract import (
    AgentSpec,
    Engine,
    ModelAnswer,
    ModelReply,
    Tool,
    ToolCall,
    ToolInvocation,
    TurnStep,
    TurnStream,
)
from decks.agents.engine.pydantic_history import ModelMessages
from decks.agents.exceptions import ModelRunError, ModelUnavailableError
from decks.agents.models import Token, ToolFinished, ToolStarted
from decks.agents.tool_errors import FailureLog, failure_text
from decks.models.chat import ChatHistory, Item, Session
from decks.models.usage import TokenUsage
from decks.settings import AzureOpenAISettings, ClaudeSettings

logger = structlog.get_logger()

# Claude Code gives no status for this, so Pydantic AI reports a server error that could pass.
NO_CLI = "Claude Code not found"

# The output of a call that a cancel stopped. The tool can have saved its change before that.
CANCELLED_CALL = "The turn was cancelled while this tool ran. Its change may be saved."

# The errors of a run. A stream that breaks raises the error of the client, not of Pydantic AI.
RUN_ERRORS = (
    AgentRunError,
    anthropic.APIError,
    openai.APIError,
    httpx2.TransportError,
)


class RunTokens:
    """Convert the usage that Pydantic AI counts."""

    @staticmethod
    def of(*usages: RunUsage | RequestUsage) -> TokenUsage:
        total = TokenUsage()
        for usage in usages:
            total = total.plus(
                TokenUsage(
                    input=usage.input_tokens,
                    cached_input=usage.cache_read_tokens,
                    output=usage.output_tokens,
                    requests=usage.requests,
                )
            )
        return total


class RunFailure:
    """Say what a failed run is for the application."""

    @staticmethod
    def of(error: Exception, usage: TokenUsage) -> ModelRunError | ModelUnavailableError:
        if isinstance(error, ModelHTTPError | anthropic.APIStatusError | openai.APIStatusError):
            status = error.status_code
            transient = (status == 429 or status >= 500) and NO_CLI not in str(error)
        else:  # without a status: the connection was lost, or the service stopped a stream
            transient = isinstance(
                error,
                ModelAPIError | anthropic.APIError | openai.APIError | httpx2.TransportError,
            )
        if transient:
            return ModelUnavailableError(detail=str(error))
        limit = isinstance(error, UsageLimitExceeded)
        kind = "MaxTurnsExceeded" if limit else type(error).__name__
        return ModelRunError(kind=kind, detail=str(error) or kind, usage=usage)


class StepLog:
    """Log the model and tool steps of one run. No content, and nothing leaves the process."""

    def __init__(self, agent: str) -> None:
        self._agent = agent
        self._run_id = uuid4().hex

    def step(
        self,
        kind: str,
        name: str,
        started: float,
        *,
        usage: RunUsage | RequestUsage | None = None,
        error: str | None = None,
    ) -> None:
        logger.info(
            "agent_step",
            trace_id=self._run_id,
            agent=self._agent,
            kind=kind,
            name=name,
            ms=round((time.monotonic() - started) * 1000),
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            error=error,
        )


class PydanticEngine(Engine):
    """Run agents with Pydantic AI. Build one with ``claude`` or ``azure``."""

    def __init__(
        self,
        model: Model,
        *,
        settings: ModelSettings,
        history_limit: int | None = None,
        prompt_cache_seconds: float = 0,
        max_tool_output_chars: int | None = None,
        strict_tools: bool = False,
    ) -> None:
        # Else it prints a banner and asks a server for new versions.
        os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
        os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")
        self._model = model
        self._settings = settings
        self._history_limit = history_limit
        self._prompt_cache_seconds = prompt_cache_seconds
        self._max_tool_output_chars = max_tool_output_chars
        self._strict_tools = strict_tools

    @classmethod
    def claude(
        cls, name: str, settings: ClaudeSettings, *, history_limit: int | None = None
    ) -> Self:
        """The Claude model ``name`` on the subscription, through Claude Code.

        Claude Code reads its token only from the environment, so this sets it for the process.
        """
        if settings.oauth_token is not None:
            os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = settings.oauth_token.get_secret_value()
        provider = ClaudeAgentProvider(cwd=tempfile.gettempdir())
        return cls(
            ClaudeAgentModel(name, provider=provider),
            settings=AnthropicModelSettings(
                anthropic_effort=settings.effort, max_tokens=limits.CLAUDE_OUTPUT_TOKENS.value
            ),
            history_limit=history_limit,
            prompt_cache_seconds=limits.CLAUDE_CACHE_SECONDS.value,
            max_tool_output_chars=limits.CLAUDE_TOOL_OUTPUT_CHARS.value,
        )

    @classmethod
    def azure(
        cls,
        client: openai.AsyncAzureOpenAI,
        settings: AzureOpenAISettings,
        deployment: str,
        *,
        history_limit: int | None = None,
    ) -> Self:
        kind = OpenAIResponsesModel if settings.api == "responses" else OpenAIChatModel
        model_settings = OpenAIChatModelSettings()
        if settings.reasoning_effort is not None:
            model_settings["openai_reasoning_effort"] = settings.reasoning_effort
        return cls(
            kind(deployment, provider=OpenAIProvider(openai_client=client)),
            settings=model_settings,
            history_limit=history_limit,
            strict_tools=True,
        )

    @property
    def history_limit(self) -> int | None:
        return self._history_limit

    @property
    def prompt_cache_seconds(self) -> float:
        return self._prompt_cache_seconds

    async def ask(self, agent: AgentSpec[None], items: str | list[Item]) -> ModelAnswer:
        asked = [{"role": "user", "content": items}] if isinstance(items, str) else items
        instructions = agent.instructions
        if not isinstance(instructions, str):
            instructions = await instructions(None)
        output_type = agent.output_type
        runner = Agent(
            self._model,
            instructions=instructions,
            output_type=NativeOutput(output_type) if output_type else str,
        )
        turns = limits.SCHEMA_ANSWER_TURNS if output_type else limits.SINGLE_ANSWER_TURNS
        usage, log, started = RunUsage(), StepLog(agent.name), time.monotonic()
        try:
            result = await runner.run(
                message_history=ModelMessages.of(asked),
                model_settings=self._settings,
                usage=usage,
                usage_limits=UsageLimits(request_limit=turns.value),
            )
        except RUN_ERRORS as error:
            log.step("model", agent.name, started, usage=usage, error=type(error).__name__)
            raise RunFailure.of(error, RunTokens.of(usage)) from error
        log.step("model", agent.name, started, usage=usage)
        output = result.output
        reply = output.model_dump_json() if isinstance(output, BaseModel) else output
        history = [*asked, {"role": "assistant", "content": reply}]
        return ModelAnswer(output=output, usage=RunTokens.of(usage), history=history)

    def stream[ContextT](
        self,
        agent: AgentSpec[ContextT],
        turn: list[Item],
        *,
        context: ContextT,
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        return PydanticTurnStream(
            self._model,
            agent,
            turn,
            settings=self._settings,
            context=context,
            session=session,
            max_turns=max_turns,
            history_limit=self._history_limit,
            max_tool_output_chars=self._max_tool_output_chars,
            strict_tools=self._strict_tools,
        )


class PydanticTurnStream[ContextT](TurnStream):
    """One turn with tools. The tools run in this process, with the context of this turn."""

    def __init__(
        self,
        model: Model,
        agent: AgentSpec[ContextT],
        turn: list[Item],
        *,
        settings: ModelSettings,
        context: ContextT,
        session: Session,
        max_turns: int,
        history_limit: int | None,
        max_tool_output_chars: int | None,
        strict_tools: bool,
    ) -> None:
        self._model = model
        self._agent = agent
        self._turn = turn
        self._settings = settings
        self._context = context
        self._session = session
        self._max_turns = max_turns
        self._history_limit = history_limit
        self._max_tool_output_chars = max_tool_output_chars
        self._strict_tools = strict_tools
        self._used = RunUsage()
        self._live: RequestUsage | None = None  # of the model call that streams now
        self._reply = ""
        self._stop = False
        self._done: set[str] = set()  # ids of the calls whose tool did its work
        self._unrecorded: dict[str, ToolCall] = {}  # the calls that the session does not have yet
        self._log = StepLog(agent.name)
        self._steps: asyncio.Queue[TurnStep | None] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None

    @property
    def usage(self) -> TokenUsage:
        live = [self._live] if self._live is not None else []
        return RunTokens.of(self._used, *live)

    @property
    def reply(self) -> str:
        return self._reply

    async def steps(self) -> AsyncIterator[TurnStep]:
        self._task = asyncio.create_task(self._run())
        self._task.add_done_callback(lambda _: self._steps.put_nowait(None))
        while (step := await self._steps.get()) is not None:
            yield step
        await self._task  # raise what stopped the run

    async def cancel(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.wait([self._task])  # no tool or write goes on after this

    async def _run(self) -> None:
        history = await self._session.get_items(self._history_limit)
        await self._session.add_items(self._turn)
        items = ChatHistory([*history, *self._turn]).trimmed()
        runner = Agent(
            self._model,
            deps_type=object,
            instructions=self._instructions(),
            tools=[self._bridge(tool) for tool in self._agent.tools],
            # A call that Pydantic AI rejects goes back to the model until the turns run out.
            retries={"tools": self._max_turns},
        )
        try:
            await self._walk(runner, items)
        except RUN_ERRORS as error:
            raise RunFailure.of(error, self.usage) from error

    async def _walk(self, runner: Agent[object, str], items: list[Item]) -> None:
        """Walk the loop of the agent here, to end it after a stop tool."""
        async with runner.iter(
            message_history=ModelMessages.of(items),
            deps=self._context,
            model_settings=self._settings,
            usage=self._used,
            usage_limits=UsageLimits(request_limit=self._max_turns),
        ) as run:
            async for node in run:
                if Agent.is_model_request_node(node):
                    if self._stop:
                        return
                    started = time.monotonic()
                    try:
                        async with node.stream(run.ctx) as stream:
                            # The run counts this call when it ends, also when it is cancelled.
                            try:
                                async for event in stream:
                                    self._live = stream.response.usage
                                    await self._text(event)
                            finally:
                                self._live = None
                    except UsageLimitExceeded:  # the turns ran out, so no call was made
                        raise
                    except RUN_ERRORS as error:
                        kind = type(error).__name__
                        self._log.step("model", self._agent.name, started, error=kind)
                        raise
                    self._log.step("model", self._agent.name, started, usage=stream.response.usage)
                elif Agent.is_call_tools_node(node):
                    parts = node.model_response.parts
                    text = "".join(p.content for p in parts if isinstance(p, TextPart))
                    if text:
                        self._reply = text
                        await self._session.add_items([{"role": "assistant", "content": text}])
                    calls = tuple(self._call(p) for p in parts if isinstance(p, ToolCallPart))
                    self._unrecorded = {call.call_id: call for call in calls}
                    await self._steps.put(TurnStep(reply=ModelReply(text, calls)))
                    async with node.stream(run.ctx) as events:
                        await self._tools(events)

    async def _text(self, event: AgentStreamEvent) -> None:
        text = ""
        if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
            text = event.part.content
        elif isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
            text = event.delta.content_delta
        if text:
            await self._steps.put(TurnStep(Token(text=text)))

    @staticmethod
    def _call(part: ToolCallPart) -> ToolCall:
        return ToolCall(part.tool_call_id, part.tool_name, part.args_as_json_str())

    async def _tools(self, events: AsyncIterable[object]) -> None:
        calls: dict[str, ToolCall] = {}
        async for event in events:
            if isinstance(event, FunctionToolCallEvent):
                call = self._call(event.part)
                calls[call.call_id] = call
                await self._steps.put(TurnStep(ToolStarted(name=call.name)))
            elif isinstance(event, FunctionToolResultEvent):
                await self._finish(calls[event.tool_call_id], event)

    async def _finish(self, call: ToolCall, event: FunctionToolResultEvent) -> None:
        result = event.part
        if isinstance(result, ToolReturnPart):
            output = result.model_response_str()
        else:
            output = result.model_response()
        if call.call_id not in self._done:  # also when no tool ran: an unknown name, or no JSON
            self._mark_failed(call.call_id)
        await self._record(call.call_id, output)  # a call that no tool ran
        if call.name in self._agent.stop_at and call.call_id in self._done:
            self._stop = True
        await self._steps.put(TurnStep(ToolFinished(name=call.name), call))

    async def _record(self, call_id: str, output: str) -> None:
        """Keep the call and its output in the session, one time. A cancel does not stop it."""
        call = self._unrecorded.pop(call_id, None)
        if call is None:
            return
        # Together, so that a cancelled call leaves no half in the session.
        write = asyncio.ensure_future(
            self._session.add_items(
                [
                    {
                        "type": "function_call",
                        "call_id": call.call_id,
                        "name": call.name,
                        "arguments": call.arguments,
                    },
                    {"type": "function_call_output", "call_id": call.call_id, "output": output},
                ]
            )
        )
        try:
            await asyncio.shield(write)
        except asyncio.CancelledError:
            await asyncio.wait([write])  # does not cancel the write, as `await write` can
            raise

    def _instructions(self) -> Any:  # noqa: ANN401
        instructions = self._agent.instructions
        if isinstance(instructions, str):
            return instructions

        async def build(ctx: RunContext[object]) -> str:
            return await instructions(self._context)

        return build

    def _mark_failed(self, call_id: str) -> None:
        if isinstance(self._context, FailureLog):
            self._context.mark_failed(call_id)

    def _bridge(self, tool: Tool[ContextT]) -> PydanticTool[object]:
        """``tool`` for Pydantic AI, run with the context of this turn."""

        async def call(ctx: RunContext[object], /, **arguments: object) -> str:
            call_id, started, failure = str(ctx.tool_call_id), time.monotonic(), None
            try:
                args = tool.args.model_validate(arguments)
                output = await tool.run(ToolInvocation(self._context, call_id), args)
                self._done.add(call_id)
            except asyncio.CancelledError:
                await self._record(call_id, CANCELLED_CALL)
                raise
            except Exception as error:  # the model reads why, and can correct the call
                output, failure = failure_text(error), type(error).__name__
            self._log.step("tool", tool.name, started, error=failure)
            output = self._capped(output)
            # Here, not when the run reports the result: a cancel can come in between.
            await self._record(call_id, output)
            return output

        # Every field is required and no other is allowed, as strict mode of OpenAI wants it.
        # The copy through JSON parts what the strict form shares, which Pydantic AI changes twice.
        schema = json.loads(json.dumps(to_strict_json_schema(tool.args)))
        # One at a time: two edits of the plan at once would lose one change.
        bridged = PydanticTool.from_schema(
            call, tool.name, tool.description, schema, takes_ctx=True, sequential=True
        )
        if self._strict_tools:
            bridged.strict = True
        return bridged

    def _capped(self, output: str) -> str:
        cap = self._max_tool_output_chars
        if cap is None or len(output) <= cap:
            return output
        return output[: cap - len(ChatHistory.ELIDED_NOTE)] + ChatHistory.ELIDED_NOTE
