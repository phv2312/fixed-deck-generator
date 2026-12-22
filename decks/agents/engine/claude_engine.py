import asyncio
import json
import tempfile
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

from agents import Agent, RunContextWrapper, function_span, generation_span, trace
from agents.items import TResponseInputItem
from agents.memory import Session
from agents.tool import FunctionTool
from agents.tool_context import ToolContext
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    CLIConnectionError,
    CLINotFoundError,
    HookMatcher,
    McpSdkServerConfig,
    Message,
    ResultError,
    ResultMessage,
    SdkMcpTool,
    StreamEvent,
    TextBlock,
    create_sdk_mcp_server,
    query,
)
from claude_agent_sdk.types import SyncHookJSONOutput
from pydantic import TypeAdapter, ValidationError

from decks import limits
from decks.agents.engine.claude_prompt import ClaudePrompt
from decks.agents.engine.interface import (
    AgentEngine,
    Answer,
    ToolCall,
    TurnStep,
    TurnStream,
)
from decks.agents.exceptions import ModelRunError, ModelUnavailableError
from decks.agents.history import HistoryTrimmer
from decks.agents.models import Token, ToolFinished, ToolStarted
from decks.models.usage import TokenUsage
from decks.settings import AgentBackend, ClaudeSettings

if TYPE_CHECKING:
    from decks.agents.context import ProjectContext

TOOL_SERVER = "app"


@dataclass(frozen=True)
class ClaudeModel:
    """The model of one engine, and how to reach it."""

    name: str
    settings: ClaudeSettings

    def options(self, system_prompt: str, *, max_turns: int) -> ClaudeAgentOptions:
        """Options that give a bare model: no tool, file or setting of Claude Code."""
        env = {
            "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
            "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1",  # else each run asks Haiku for a title
        }
        token = self.settings.oauth_token
        if token is not None:  # the subscription pays, not an API key of the environment
            env |= {"CLAUDE_CODE_OAUTH_TOKEN": token.get_secret_value()}
            env |= {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": ""}
        return ClaudeAgentOptions(
            model=self.name,
            effort=self.settings.effort,
            system_prompt=system_prompt,
            max_turns=max_turns,
            tools=[],
            setting_sources=[],
            verbatim_prompts=True,  # else `@/path` in a message makes the CLI attach that file
            strict_mcp_config=True,
            include_partial_messages=True,  # the only count of an interrupted call
            extra_args={"no-session-persistence": None},
            cwd=tempfile.gettempdir(),
            env=env,
        )

    async def messages(
        self, prompt: ClaudePrompt, options: ClaudeAgentOptions, usage: "ClaudeUsage"
    ) -> AsyncGenerator[Message]:
        """Run ``prompt`` and count it in ``usage``. Close it to stop the CLI.

        Raise the error of the application for every way in which the run can fail.
        """
        result = None
        try:
            run = query(prompt=prompt.messages(), options=options)
            # An async generator that the SDK declares as an iterator: closing it stops the CLI.
            async with aclosing(cast(AsyncGenerator[Message], run)) as messages:
                async for message in messages:
                    if isinstance(message, StreamEvent):
                        usage.read(message.event)
                    elif isinstance(message, ResultMessage):
                        result = message
                    yield message
        except Exception as error:  # the SDK also raises a bare ``Exception``
            raise ClaudeFailure.of(error, usage.total) from error
        if result is None or result.is_error:
            raise ClaudeFailure.of(result or CLIConnectionError("no result"), usage.total)


class ClaudeUsage:
    """Count the tokens of each model call as it streams, so that a stopped run has a count."""

    def __init__(self) -> None:
        self._done = TokenUsage()
        self._call = TokenUsage()

    @property
    def total(self) -> TokenUsage:
        return self._done.plus(self._call)

    def read(self, event: dict[str, Any]) -> None:
        """Take the counts of one raw stream event of the API."""
        if event["type"] == "message_start":
            self._done, usage = self.total, event["message"]["usage"]
            cached = usage.get("cache_read_input_tokens") or 0
            written = usage.get("cache_creation_input_tokens") or 0
            self._call = TokenUsage(
                input=usage["input_tokens"] + cached + written,
                cached_input=cached,
                output=usage.get("output_tokens") or 0,
                requests=1,
            )
        elif event["type"] == "message_delta":
            output = (event.get("usage") or {}).get("output_tokens")
            if output is not None:  # the count of the whole call so far
                self._call = self._call.model_copy(update={"output": output})


class ClaudeFailure:
    """Say what a failed run of Claude is for the application."""

    @staticmethod
    def of(error: Exception | ResultMessage, usage: TokenUsage) -> Exception:
        if isinstance(error, ResultMessage):
            status, subtype = error.api_error_status, error.subtype
            detail = error.result or "; ".join(error.errors or []) or subtype
        else:
            status = error.api_error_status if isinstance(error, ResultError) else None
            subtype = error.subtype if isinstance(error, ResultError) else None
            detail = str(error)
        lost = isinstance(error, CLIConnectionError) and not isinstance(error, CLINotFoundError)
        if lost or (status is not None and (status == 429 or status >= 500)):
            return ModelUnavailableError(detail=detail)
        kind = "MaxTurnsExceeded" if subtype == "error_max_turns" else type(error).__name__
        return ModelRunError(kind=kind, detail=detail or kind, usage=usage)


class ClaudeEngine(AgentEngine):
    """Run agents with the Claude Agent SDK, on the Claude subscription of the user."""

    KEY = AgentBackend.CLAUDE

    def __init__(self, model: ClaudeModel, *, history_limit: int | None = None) -> None:
        self._model = model
        self._history_limit = history_limit

    @property
    def history_limit(self) -> int | None:
        return self._history_limit

    @property
    def prompt_cache_seconds(self) -> float:
        return limits.CLAUDE_CACHE_SECONDS.value

    async def ask(self, agent: Agent[None], items: str | list[TResponseInputItem]) -> Answer:
        system = await agent.get_system_prompt(RunContextWrapper(None)) or ""
        options = self._model.options(system, max_turns=limits.SINGLE_ANSWER_TURNS.value)
        adapter = None
        if isinstance(agent.output_type, type):
            adapter = TypeAdapter(agent.output_type)
            options = replace(
                options,
                max_turns=limits.SCHEMA_ANSWER_TURNS.value,
                output_format={"type": "json_schema", "schema": adapter.json_schema()},
            )
        usage, texts, result = ClaudeUsage(), [], None
        with trace(agent.name), generation_span(model=self._model.name) as span:
            try:
                prompt = ClaudePrompt.of(items)
                async with aclosing(self._model.messages(prompt, options, usage)) as messages:
                    async for message in messages:
                        if isinstance(message, AssistantMessage) and message.error is None:
                            texts += [b.text for b in message.content if isinstance(b, TextBlock)]
                        elif isinstance(message, ResultMessage):
                            result = message
            finally:
                span.span_data.usage = self.span_usage(usage.total)
        assert result is not None  # else the run raised
        output: Any = "".join(texts)
        reply = output
        if adapter is not None:
            try:
                output = adapter.validate_python(result.structured_output)
            except ValidationError as error:
                raise ModelRunError(
                    kind="InvalidOutput", detail=str(error), usage=usage.total
                ) from error
            reply = json.dumps(result.structured_output, ensure_ascii=False)
        asked: list[TResponseInputItem] = (
            [{"role": "user", "content": items}] if isinstance(items, str) else items
        )
        history: list[TResponseInputItem] = [*asked, {"role": "assistant", "content": reply}]
        return Answer(output=output, usage=usage.total, history=history)

    def stream(
        self,
        agent: Agent["ProjectContext"],
        turn: list[TResponseInputItem],
        *,
        context: "ProjectContext",
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        return ClaudeTurnStream(
            self._model,
            agent,
            turn,
            context=context,
            session=session,
            max_turns=max_turns,
            history_limit=self._history_limit,
        )

    @staticmethod
    def span_usage(usage: TokenUsage) -> dict[str, Any]:
        return {"input_tokens": usage.input, "output_tokens": usage.output}


class ClaudeTurnStream(TurnStream):
    """One turn with tools. The tools run in this process, with the context of this turn.

    The stream keeps the session in the items of the OpenAI Agents SDK, so that the chat reads
    the same with both backends.
    """

    def __init__(
        self,
        model: ClaudeModel,
        agent: Agent["ProjectContext"],
        turn: list[TResponseInputItem],
        *,
        context: "ProjectContext",
        session: Session,
        max_turns: int,
        history_limit: int | None,
    ) -> None:
        self._model = model
        self._agent = agent
        self._turn = turn
        self._context = context
        self._session = session
        self._max_turns = max_turns
        self._history_limit = history_limit
        self._usage = ClaudeUsage()
        self._reply = ""
        self._steps: asyncio.Queue[TurnStep | None] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._writes = asyncio.Lock()  # tools can run at the same time
        self._trace = trace(agent.name)

    @property
    def usage(self) -> TokenUsage:
        return self._usage.total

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
        await self._keep(*self._turn)
        trimmed = HistoryTrimmer().trim([*history, *self._turn])
        prompt = ClaudePrompt.of(self._turn, history=trimmed[: len(trimmed) - len(self._turn)])
        system = await self._agent.get_system_prompt(RunContextWrapper(self._context)) or ""
        options = self._with_tools(self._model.options(system, max_turns=self._max_turns))
        self._trace.start()
        try:
            with generation_span(model=self._model.name, parent=self._trace) as span:
                try:
                    run = self._model.messages(prompt, options, self._usage)
                    async with aclosing(run) as messages:
                        async for message in messages:
                            await self._read(message)
                finally:
                    span.span_data.usage = ClaudeEngine.span_usage(self.usage)
        finally:
            self._trace.finish()

    async def _read(self, message: object) -> None:
        if isinstance(message, StreamEvent):
            delta = message.event.get("delta") or {}
            if delta.get("type") == "text_delta":
                await self._steps.put(TurnStep(Token(text=delta["text"])))
        elif isinstance(message, AssistantMessage) and message.error is None:
            text = "".join(b.text for b in message.content if isinstance(b, TextBlock))
            if text:
                self._reply = text
                await self._keep({"role": "assistant", "content": text})

    async def _keep(self, *items: TResponseInputItem) -> None:
        async with self._writes:
            await self._session.add_items(list(items))

    def _with_tools(self, options: ClaudeAgentOptions) -> ClaudeAgentOptions:
        tools = [t for t in self._agent.tools if isinstance(t, FunctionTool)]
        if not tools:
            return options
        stop = self._agent.tool_use_behavior
        names = stop.get("stop_at_tool_names", []) if isinstance(stop, dict) else []
        matchers = [
            HookMatcher(matcher=f"mcp__{TOOL_SERVER}__{name}", hooks=[self._stop]) for name in names
        ]
        return replace(
            options,
            mcp_servers={TOOL_SERVER: self._server(tools)},
            allowed_tools=[f"mcp__{TOOL_SERVER}__{t.name}" for t in tools],
            hooks={"PostToolUse": matchers} if matchers else None,
        )

    def _server(self, tools: list[FunctionTool]) -> McpSdkServerConfig:
        return create_sdk_mcp_server(TOOL_SERVER, tools=[self._bridge(t) for t in tools])

    def _bridge(self, tool: FunctionTool) -> SdkMcpTool[Any]:
        """``tool`` for Claude, run with the context of this turn and its own error handling."""

        async def handler(args: dict[str, Any]) -> dict[str, Any]:
            call_id = f"call_{uuid4().hex}"
            arguments = json.dumps(args, ensure_ascii=False)
            call: TResponseInputItem = {
                "type": "function_call",
                "call_id": call_id,
                "name": tool.name,
                "arguments": arguments,
            }
            await self._keep(call)
            await self._steps.put(TurnStep(ToolStarted(name=tool.name)))
            tool_context = ToolContext(
                self._context,
                tool_name=tool.name,
                tool_call_id=call_id,
                tool_arguments=arguments,
            )
            with function_span(tool.name, parent=self._trace):
                output = str(await tool.on_invoke_tool(tool_context, arguments))
            await self._keep({"type": "function_call_output", "call_id": call_id, "output": output})
            finished = ToolCall(call_id, tool.name, arguments)
            await self._steps.put(TurnStep(ToolFinished(name=tool.name), finished))
            return {"content": [{"type": "text", "text": output}]}

        return SdkMcpTool(tool.name, tool.description, tool.params_json_schema, handler)

    @staticmethod
    async def _stop(data: object, tool_use_id: str | None, context: object) -> SyncHookJSONOutput:
        return {"continue_": False, "stopReason": "stop_at_tool"}
