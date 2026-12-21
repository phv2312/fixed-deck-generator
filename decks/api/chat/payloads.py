from collections.abc import AsyncIterator
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from decks.agents.models import StreamEvent
from decks.api.chat.models import ChatMessage, ChatTranscript, Role, ToolCall, ToolStatus
from decks.api.payloads import QuestionResponse
from decks.limits import MESSAGE_CHARS


class ChatMessageCreate(BaseModel):
    """Request body to send one chat message."""

    model_config = ConfigDict(extra="forbid")

    message: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MESSAGE_CHARS.value),
    ] = Field(
        description="The text of the user message.", examples=["Make a deck for the sales team."]
    )


class ToolCallResponse(BaseModel):
    """One tool call of an assistant turn."""

    id: str = Field(description="Id of the tool call.")
    name: str = Field(description="Name of the tool.")
    status: ToolStatus = Field(
        description="`done` when the call has an output. Without one: `running` during a turn, "
        "else `error` (the turn stopped before the call finished)."
    )
    duration_ms: int | None = Field(description="Run time in ms. Null: chat.json does not keep it.")

    @classmethod
    def from_call(cls, call: ToolCall) -> Self:
        return cls(id=call.id, name=call.name, status=call.status, duration_ms=call.duration_ms)


class ChatMessageResponse(BaseModel):
    """One message of the chat."""

    id: str = Field(description="Stable id of the message.")
    role: Role = Field(description="Who wrote the message.")
    text: str = Field(description="Text of the message. An assistant turn may have none.")
    tool_calls: list[ToolCallResponse] = Field(description="Tool calls of an assistant turn.")
    question: QuestionResponse | None = Field(
        description="The question that this assistant turn asks, or null."
    )

    @classmethod
    def from_message(cls, message: ChatMessage) -> Self:
        question = message.question
        return cls(
            id=message.id,
            role=message.role,
            text=message.text,
            tool_calls=[ToolCallResponse.from_call(c) for c in message.tool_calls],
            question=QuestionResponse.from_question(question) if question is not None else None,
        )


class ChatHistoryResponse(BaseModel):
    """Response body for the chat of a project: the whole transcript, oldest message first."""

    messages: list[ChatMessageResponse] = Field(description="The messages, oldest first.")
    running: bool = Field(description="Whether a chat turn runs now.")
    pending_question: QuestionResponse | None = Field(
        description="The question that waits for an answer, or null."
    )

    @classmethod
    def from_transcript(cls, transcript: ChatTranscript) -> Self:
        pending = transcript.pending_question
        return cls(
            messages=[ChatMessageResponse.from_message(m) for m in transcript.messages],
            running=transcript.running,
            pending_question=QuestionResponse.from_question(pending)
            if pending is not None
            else None,
        )


class ServerSentEvents:
    def __init__(self, events: AsyncIterator[StreamEvent]) -> None:
        self._events = events

    def __aiter__(self) -> AsyncIterator[str]:
        return self._encode()

    async def _encode(self) -> AsyncIterator[str]:
        async for event in self._events:
            yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"
