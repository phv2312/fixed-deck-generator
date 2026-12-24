import json
from collections.abc import AsyncIterator, Sequence

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel


def tool_call(name: str, arguments: object) -> ToolCallPart:
    return ToolCallPart(name, json.dumps(arguments), tool_call_id=name)


class ScriptedModel(FunctionModel):
    """Answer each model call with the next of ``replies``: a text or one tool call."""

    def __init__(self, replies: Sequence[str | ToolCallPart]) -> None:
        super().__init__(function=self._respond, stream_function=self._stream)
        self._replies = list(replies)

    def assert_complete(self) -> None:
        assert not self._replies, f"{len(self._replies)} replies are left"

    async def _respond(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        reply = self._replies.pop(0)
        return ModelResponse(parts=[TextPart(reply) if isinstance(reply, str) else reply])

    async def _stream(
        self, messages: list[ModelMessage], info: AgentInfo
    ) -> AsyncIterator[str | DeltaToolCalls]:
        reply = self._replies.pop(0)
        if isinstance(reply, str):
            yield reply
        else:
            yield {
                0: DeltaToolCall(reply.tool_name, str(reply.args), tool_call_id=reply.tool_call_id)
            }
