from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from agents import (
    Agent,
    RawResponsesStreamEvent,
    RunConfig,
    RunItemStreamEvent,
    Runner,
    RunResultStreaming,
    ToolCallItem,
    ToolCallOutputItem,
)
from agents import StreamEvent as SdkStreamEvent
from agents.exceptions import AgentsException
from agents.items import TResponseInputItem
from agents.memory import Session
from agents.usage import Usage
from openai.types.responses import ResponseFunctionToolCall, ResponseTextDeltaEvent

from decks import limits
from decks.agents.engine.interface import (
    AgentEngine,
    Answer,
    ToolCall,
    TurnStep,
    TurnStream,
)
from decks.agents.exceptions import ModelRunError
from decks.agents.models import StreamEvent, Token, ToolFinished, ToolStarted
from decks.models.usage import TokenUsage
from decks.settings import AgentBackend

if TYPE_CHECKING:
    from decks.agents.context import ProjectContext


class SdkEventMapper:
    def __init__(self) -> None:
        self._calls: dict[str, ResponseFunctionToolCall] = {}

    def map(self, event: SdkStreamEvent) -> StreamEvent | None:
        if isinstance(event, RawResponsesStreamEvent):
            data = event.data
            return Token(text=data.delta) if isinstance(data, ResponseTextDeltaEvent) else None
        if not isinstance(event, RunItemStreamEvent):
            return None
        item = event.item
        if isinstance(item, ToolCallItem) and isinstance(item.raw_item, ResponseFunctionToolCall):
            self._calls[item.raw_item.call_id] = item.raw_item
            return ToolStarted(name=item.raw_item.name)
        if call := self.finished_call(event):
            return ToolFinished(name=call.name)
        return None

    def finished_call(self, event: SdkStreamEvent) -> ResponseFunctionToolCall | None:
        """The tool call that ``event`` has the output of, or ``None``."""
        if not isinstance(event, RunItemStreamEvent):
            return None
        item = event.item
        if not isinstance(item, ToolCallOutputItem) or not isinstance(item.raw_item, dict):
            return None
        return self._calls.get(str(item.raw_item.get("call_id", "")))


class OpenAIEngine(AgentEngine):
    """Run agents with the ``Runner`` of the OpenAI Agents SDK, with the model of ``run_config``."""

    KEY = AgentBackend.OPENAI

    def __init__(self, run_config: RunConfig) -> None:
        self._run_config = run_config

    @property
    def prompt_cache_seconds(self) -> float:
        return 0  # Azure decides what it caches: no run waits for another one

    @property
    def history_limit(self) -> int | None:
        settings = self._run_config.session_settings
        return settings.limit if settings else None

    async def ask(self, agent: Agent[None], items: str | list[TResponseInputItem]) -> Answer:
        try:
            result = await Runner.run(
                agent,
                items,
                run_config=self._run_config,
                max_turns=limits.SINGLE_ANSWER_TURNS.value,
            )
        except AgentsException as error:
            run = error.run_data
            raise ModelRunError(
                kind=type(error).__name__,
                detail=str(error),
                usage=_token_usage(run.context_wrapper.usage) if run else TokenUsage(),
            ) from error
        return Answer(
            output=result.final_output,
            usage=_token_usage(result.context_wrapper.usage),
            history=result.to_input_list(),
        )

    def stream(
        self,
        agent: Agent["ProjectContext"],
        turn: list[TResponseInputItem],
        *,
        context: "ProjectContext",
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        result = Runner.run_streamed(
            agent,
            turn,
            context=context,
            session=session,
            run_config=self._run_config,
            max_turns=max_turns,
        )
        return OpenAITurnStream(result)


class OpenAITurnStream(TurnStream):
    def __init__(self, result: RunResultStreaming) -> None:
        self._result = result

    async def steps(self) -> AsyncIterator[TurnStep]:
        mapper = SdkEventMapper()
        async for raw in self._result.stream_events():
            event = mapper.map(raw)
            call = mapper.finished_call(raw)
            finished = ToolCall(call.call_id, call.name, call.arguments) if call else None
            if event is not None or finished is not None:
                yield TurnStep(event, finished)

    @property
    def usage(self) -> TokenUsage:
        return _token_usage(self._result.context_wrapper.usage)

    @property
    def reply(self) -> str:
        return str(self._result.final_output or "")

    async def cancel(self) -> None:
        # The SDK run goes on in its own task.
        if not self._result.is_complete:
            self._result.cancel()


def _token_usage(usage: Usage) -> TokenUsage:
    """Convert the usage that the SDK counted for a run."""
    return TokenUsage(
        input=usage.input_tokens,
        cached_input=usage.input_tokens_details.cached_tokens,
        output=usage.output_tokens,
        requests=usage.requests,
    )
