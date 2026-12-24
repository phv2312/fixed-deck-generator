import json
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import dataclass
from typing import Any

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models import StreamedResponse
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel
from pydantic_ai.usage import RequestUsage


@dataclass(frozen=True)
class FunctionCall:
    name: str
    arguments: str
    call_id: str


def function_call(name: str, arguments: object, *, call_id: str) -> FunctionCall:
    text = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return FunctionCall(name, text, call_id)


type Reply = Sequence[FunctionCall | str] | str | Exception


class ScriptedModel(FunctionModel):
    """Answer each model call with the next of ``replies``, streamed or not.

    ``calls`` holds the messages of each call.
    """

    def __init__(self, replies: Sequence[Reply], *, usage: RequestUsage | None = None) -> None:
        super().__init__(function=self._respond, stream_function=self._answer)
        self._replies = list(replies)
        self._usage_of_a_call = usage
        self.calls: list[list[ModelMessage]] = []

    @property
    def remaining_steps(self) -> int:
        return len(self._replies)

    def assert_complete(self) -> None:
        assert not self._replies, f"{len(self._replies)} replies are left"

    def _next(self, messages: list[ModelMessage]) -> Sequence[FunctionCall | str]:
        self.calls.append(list(messages))
        assert self._replies, "the script has no reply left"
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return [reply] if isinstance(reply, str) else reply

    async def _respond(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        parts = [
            TextPart(p)
            if isinstance(p, str)
            else ToolCallPart(p.name, p.arguments, tool_call_id=p.call_id)
            for p in self._next(messages)
        ]
        if self._usage_of_a_call is None:
            return ModelResponse(parts=parts)
        return ModelResponse(parts=parts, usage=copy(self._usage_of_a_call))

    async def _answer(
        self, messages: list[ModelMessage], info: AgentInfo
    ) -> AsyncIterator[str | DeltaToolCalls]:
        for index, part in enumerate(self._next(messages)):
            if isinstance(part, str):
                yield part
            else:
                yield {index: DeltaToolCall(part.name, part.arguments, tool_call_id=part.call_id)}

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
