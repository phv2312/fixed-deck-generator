"""The Claude engine with a scripted ``query``: it stands in for the CLI and calls the tools."""

import asyncio
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from agents import Agent, RunContextWrapper, StopAtTools, function_tool
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    McpSdkServerConfig,
    ResultMessage,
    SdkMcpTool,
    StreamEvent,
    TextBlock,
)
from pydantic import BaseModel, SecretStr

from decks.agents.context import ProjectContext
from decks.agents.engine import claude_engine
from decks.agents.engine.claude_engine import ClaudeEngine, ClaudeModel
from decks.agents.exceptions import ModelRunError, ModelUnavailableError
from decks.api.chat.models import ChatTranscript
from decks.repos import Repos
from decks.settings import ClaudeSettings
from tests.agents.conftest import make_context

USAGE = {"input_tokens": 10, "cache_read_input_tokens": 60, "cache_creation_input_tokens": 30}


def stream(event: dict[str, Any]) -> StreamEvent:
    return StreamEvent(uuid="u", session_id="s", event=event)


def started() -> StreamEvent:
    return stream({"type": "message_start", "message": {"usage": USAGE}})


def counted(output: int) -> StreamEvent:
    return stream({"type": "message_delta", "usage": {"output_tokens": output}})


def said(text: str) -> AssistantMessage:
    return AssistantMessage(content=[TextBlock(text=text)], model="sonnet")


def done(
    *,
    subtype: str = "success",
    status: int | None = None,
    failed: bool = False,
    output: object = None,
) -> ResultMessage:
    return ResultMessage(
        subtype=subtype,
        duration_ms=1,
        duration_api_ms=1,
        is_error=failed,
        num_turns=1,
        session_id="s",
        api_error_status=status,
        structured_output=output,
    )


type Script = Callable[[ClaudeAgentOptions], AsyncIterator[object]]


def script(monkeypatch: pytest.MonkeyPatch, run: Script) -> None:
    async def query(*, prompt: object, options: ClaudeAgentOptions) -> AsyncIterator[object]:
        async for message in run(options):
            yield message

    monkeypatch.setattr(claude_engine, "query", query)


@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch) -> dict[str, SdkMcpTool[Any]]:
    """The tools that the engine gives to the CLI, by name, to call them as the CLI does."""
    served: dict[str, SdkMcpTool[Any]] = {}
    real = claude_engine.create_sdk_mcp_server

    def create(name: str, tools: list[SdkMcpTool[Any]]) -> McpSdkServerConfig:
        served.update({t.name: t for t in tools})
        return real(name, tools=tools)

    monkeypatch.setattr(claude_engine, "create_sdk_mcp_server", create)
    return served


def engine(*, token: str | None = None) -> ClaudeEngine:
    secret = SecretStr(token) if token else None
    settings = ClaudeSettings.model_construct(oauth_token=secret, effort=None)
    return ClaudeEngine(ClaudeModel("sonnet", settings), history_limit=20)


class Verdict(BaseModel):
    passed: bool


async def test_an_answer_counts_cached_tokens_as_input(monkeypatch: pytest.MonkeyPatch) -> None:
    async def run(options: ClaudeAgentOptions) -> AsyncIterator[object]:
        for message in (started(), counted(5), said("pong"), done()):
            yield message

    script(monkeypatch, run)
    answer = await engine().ask(Agent[None](name="echo", instructions="echo"), "ping")

    assert answer.output == "pong"
    assert (answer.usage.input, answer.usage.cached_input, answer.usage.output) == (100, 60, 5)
    assert answer.usage.requests == 1
    assert [item.get("role") for item in answer.history] == ["user", "assistant"]


async def test_an_output_type_is_read_from_the_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run(options: ClaudeAgentOptions) -> AsyncIterator[object]:
        assert options.output_format is not None and options.max_turns is not None
        assert options.max_turns > 1
        yield done(output={"passed": True})

    script(monkeypatch, run)
    agent = Agent[None](name="review", instructions="judge", output_type=Verdict)

    assert (await engine().ask(agent, "look")).output == Verdict(passed=True)


@pytest.mark.parametrize(
    ("result", "error"),
    [
        (done(failed=True, status=429), ModelUnavailableError),
        (done(failed=True, status=401), ModelRunError),
        (done(failed=True, subtype="error_max_turns"), ModelRunError),
    ],
)
async def test_a_failed_run_raises_the_error_of_the_application(
    monkeypatch: pytest.MonkeyPatch, result: ResultMessage, error: type[Exception]
) -> None:
    async def run(options: ClaudeAgentOptions) -> AsyncIterator[object]:
        yield result

    script(monkeypatch, run)
    with pytest.raises(error):
        await engine().ask(Agent[None](name="echo", instructions="echo"), "ping")


async def test_any_error_of_the_sdk_is_a_failed_run_with_its_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run(options: ClaudeAgentOptions) -> AsyncIterator[object]:
        yield started()
        raise Exception("Control request timeout: initialize")  # noqa: TRY002, TRY003 (as the SDK)

    script(monkeypatch, run)
    with pytest.raises(ModelRunError) as raised:
        await engine().ask(Agent[None](name="echo", instructions="echo"), "ping")

    assert raised.value.usage.input == 100


async def test_the_token_pays_and_no_api_key_of_the_environment() -> None:
    options = ClaudeModel("sonnet", engine(token="t")._model.settings).options("x", max_turns=1)

    assert options.env["CLAUDE_CODE_OAUTH_TOKEN"] == "t"
    assert options.env["ANTHROPIC_API_KEY"] == ""
    assert (options.tools, options.setting_sources) == ([], [])


@function_tool
async def note(ctx: RunContextWrapper[ProjectContext], text: str) -> str:
    """Keep a note."""
    return f"{ctx.context.repos.project_id}: {text}"


async def test_a_turn_runs_the_tool_with_the_context_and_keeps_the_chat(
    monkeypatch: pytest.MonkeyPatch, repos: Repos, tools: dict[str, SdkMcpTool[Any]]
) -> None:
    async def run(options: ClaudeAgentOptions) -> AsyncIterator[object]:
        assert options.hooks is not None and "PostToolUse" in options.hooks
        yield started()
        await tools["note"].handler({"text": "hi"})
        yield stream({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Ok"}})
        yield counted(7)
        yield said("Ok")
        yield done()

    script(monkeypatch, run)
    context: ProjectContext = make_context(repos)
    agent = Agent[ProjectContext](
        name="notes",
        instructions="note",
        tools=[note],
        tool_use_behavior=StopAtTools(stop_at_tool_names=["note"]),
    )
    turn = engine().stream(
        agent, [{"role": "user", "content": "go"}], context=context, session=repos.chat, max_turns=3
    )

    steps = [step async for step in turn.steps()]

    assert [s.event.type for s in steps if s.event] == ["tool_started", "tool_finished", "token"]
    assert [s.finished.name for s in steps if s.finished] == ["note"]
    assert (turn.reply, turn.usage.output) == ("Ok", 7)
    items = await repos.chat.get_items()
    assert items[2].get("output") == "demo: hi"
    user, reply = ChatTranscript(items).messages
    assert (user.text, reply.text) == ("go", "Ok")
    assert [(c.name, c.status) for c in reply.tool_calls] == [("note", "done")]


async def test_a_cancelled_turn_stops_and_keeps_its_count(
    monkeypatch: pytest.MonkeyPatch, repos: Repos
) -> None:
    stopped = asyncio.Event()

    async def run(options: ClaudeAgentOptions) -> AsyncIterator[object]:
        yield started()
        yield stream({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "A"}})
        try:
            await asyncio.Event().wait()  # until cancelled
        finally:
            stopped.set()

    script(monkeypatch, run)
    turn = engine().stream(
        Agent[ProjectContext](name="slow", instructions="go"),
        [{"role": "user", "content": "go"}],
        context=make_context(repos),
        session=repos.chat,
        max_turns=3,
    )
    steps = turn.steps()
    await anext(steps)

    await turn.cancel()

    assert stopped.is_set()  # the run is over when cancel returns

    assert turn.usage.input == 100
