import json
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from pydantic_ai.messages import (
    ModelMessage,
    SystemPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import StreamedResponse
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel
from pydantic_ai.usage import RequestUsage

from decks import limits
from decks.agents.context import ProjectContext
from decks.agents.engine import AgentSpec, Engine, ModelAnswer, TurnStream
from decks.agents.engine.pydantic_engine import PydanticEngine
from decks.agents.exceptions import ModelRunError
from decks.models.chat import Item, Session
from decks.models.usage import TokenUsage


@dataclass(frozen=True)
class AskCall:
    input: list[Item]


class ScriptedEngine(Engine):
    """Answer ``ask`` with the next of ``replies``: a text, or an error to raise."""

    def __init__(self, replies: Sequence[str | Exception] = ()) -> None:
        self._replies = list(replies)
        self.calls: list[AskCall] = []

    @property
    def history_limit(self) -> int | None:
        return None

    @property
    def prompt_cache_seconds(self) -> float:
        return 0

    @property
    def remaining(self) -> int:
        return len(self._replies)

    def assert_complete(self) -> None:
        assert not self._replies, f"{len(self._replies)} replies are left"

    async def ask(self, agent: AgentSpec[None], items: str | list[Item]) -> ModelAnswer:
        asked = [{"role": "user", "content": items}] if isinstance(items, str) else list(items)
        self.calls.append(AskCall(asked))
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        usage = TokenUsage(requests=1)
        output: object = reply
        if agent.output_type is not None:
            try:
                output = agent.output_type.model_validate_json(reply)
            except ValidationError as error:
                raise ModelRunError(kind="InvalidOutput", detail=str(error), usage=usage) from error
        history = [*asked, {"role": "assistant", "content": reply}]
        return ModelAnswer(output=output, usage=usage, history=history)

    def stream[ContextT](
        self,
        agent: AgentSpec[ContextT],
        turn: list[Item],
        *,
        context: ContextT,
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        raise NotImplementedError


@dataclass(frozen=True)
class FunctionCall:
    name: str
    arguments: str
    call_id: str


def function_call(name: str, arguments: object, *, call_id: str) -> FunctionCall:
    text = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return FunctionCall(name, text, call_id)


def assistant_message(text: str) -> str:
    return text


type Reply = Sequence[FunctionCall | str] | Exception


class ScriptedModel(FunctionModel):
    """Answer each model call of a turn with the next of ``replies``.

    ``calls`` holds the input of each call, as items of chat.json.
    """

    def __init__(self, replies: Sequence[Reply], *, usage: RequestUsage | None = None) -> None:
        super().__init__(stream_function=self._answer)
        self._replies = list(replies)
        self._usage_of_a_call = usage
        self.calls: list[AskCall] = []

    @property
    def remaining_steps(self) -> int:
        return len(self._replies)

    def assert_complete(self) -> None:
        assert not self._replies, f"{len(self._replies)} replies are left"

    @asynccontextmanager
    async def request_stream(
        self,
        *args: Any,  # noqa: ANN401
        **kwargs: Any,  # noqa: ANN401
    ) -> AsyncIterator[StreamedResponse]:
        async with super().request_stream(*args, **kwargs) as response:
            yield response if self._usage_of_a_call is None else self._counted(response)

    def _counted(self, response: StreamedResponse) -> StreamedResponse:
        """``response`` that reports the usage of this script, not an estimate."""
        usage = self._usage_of_a_call
        events = response._get_event_iterator

        async def counted() -> AsyncIterator[Any]:
            async for event in events():
                yield event
            response._usage = copy(usage)

        response._get_event_iterator = counted
        return response

    async def _answer(
        self, messages: list[ModelMessage], info: AgentInfo
    ) -> AsyncIterator[str | DeltaToolCalls]:
        self.calls.append(AskCall([item for m in messages for item in self._items(m)]))
        assert self._replies, "the script has no reply left"
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        for index, part in enumerate(reply):
            if isinstance(part, str):
                yield part
            else:
                yield {index: DeltaToolCall(part.name, part.arguments, tool_call_id=part.call_id)}

    @staticmethod
    def _items(message: ModelMessage) -> Iterator[Item]:
        for part in message.parts:
            if isinstance(part, SystemPromptPart):
                yield {"role": "developer", "content": part.content}
            elif isinstance(part, UserPromptPart):
                # A model without a system role after the first message gets it in these tags.
                text = str(part.content)
                if text.startswith("<system>"):
                    text = text.removeprefix("<system>").removesuffix("</system>")
                    yield {"role": "developer", "content": text}
                else:
                    yield {"role": "user", "content": part.content}
            elif isinstance(part, TextPart):
                yield {"role": "assistant", "content": part.content}
            elif isinstance(part, ToolCallPart):
                yield {
                    "type": "function_call",
                    "call_id": part.tool_call_id,
                    "name": part.tool_name,
                    "arguments": part.args_as_json_str(),
                }
            elif isinstance(part, ToolReturnPart):
                output = part.model_response_str()
                yield {
                    "type": "function_call_output",
                    "call_id": part.tool_call_id,
                    "output": output,
                }


def scripted_engine(model: ScriptedModel) -> PydanticEngine:
    """The engine of the app with ``model``."""
    return PydanticEngine(model, settings={})


async def run_turn(
    model: ScriptedModel,
    agent: AgentSpec[ProjectContext],
    message: str,
    context: ProjectContext,
    *,
    max_turns: int = limits.TURN_MODEL_CALLS.value,
) -> list[str]:
    """Run one turn of ``agent`` in the chat of the project. Return the outputs of its tools."""
    before = len(await context.repos.chat.get_items())
    stream = scripted_engine(model).stream(
        agent,
        [{"role": "user", "content": message}],
        context=context,
        session=context.repos.chat,
        max_turns=max_turns,
    )
    async for _ in stream.steps():
        pass
    items = (await context.repos.chat.get_items())[before:]
    return [i["output"] for i in items if i.get("type") == "function_call_output"]
