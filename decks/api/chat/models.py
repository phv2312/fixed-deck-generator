from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Self

from pydantic import BaseModel, Field, ValidationError
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)

from decks.agents.models import Question
from decks.repos import Repos

QUESTION_TOOL = "ask_user_question"

type ToolStatus = Literal["running", "done", "error"]
type Role = Literal["user", "assistant"]


class ToolCall(BaseModel):
    """One tool call of an assistant turn."""

    id: str
    name: str
    status: ToolStatus
    duration_ms: int | None = Field(
        default=None, description="Not stored in the conversation, so it is always None for now."
    )


class ChatMessage(BaseModel):
    """One message of the chat. An assistant message has the tool calls of its turn."""

    id: str
    role: Role
    text: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    question: Question | None = None


@dataclass
class _RawCall:
    id: str
    name: str
    arguments: dict[str, object]
    finished: bool = False

    @property
    def question(self) -> Question | None:
        if self.name != QUESTION_TOOL or "question" not in self.arguments:
            return None
        try:
            return Question.model_validate(self.arguments)
        except ValidationError:
            return None

    def to_tool_call(self, *, running: bool) -> ToolCall:
        if self.finished:
            status: ToolStatus = "done"
        else:
            status = "running" if running else "error"
        return ToolCall(id=self.id, name=self.name, status=status)


@dataclass
class _Turn:
    id: str
    role: Role
    texts: list[str] = field(default_factory=list)
    calls: list[_RawCall] = field(default_factory=list)

    @property
    def question(self) -> Question | None:
        asked = [q for call in self.calls if (q := call.question) is not None]
        return asked[-1] if asked else None

    def to_message(self, *, running: bool) -> ChatMessage:
        return ChatMessage(
            id=self.id,
            role=self.role,
            text="\n\n".join(self.texts),
            tool_calls=[call.to_tool_call(running=running) for call in self.calls],
            question=self.question,
        )


class ChatTranscript:
    """The chat of a project as the UI shows it, read from the messages of its conversation.

    A user prompt starts a user message. The model responses that follow it make one assistant
    message. Thinking, state and the reports of the writers are skipped.
    """

    def __init__(self, messages: Sequence[ModelMessage], *, running: bool = False) -> None:
        self._running = running
        self._turns = self._parse(messages)

    @classmethod
    async def load(cls, repos: Repos) -> Self:
        conversation = await repos.conversation.load(repos.project_id)
        return cls(conversation.messages if conversation else [])

    @property
    def running(self) -> bool:
        return self._running

    @property
    def messages(self) -> list[ChatMessage]:
        last = len(self._turns) - 1
        return [
            turn.to_message(running=self._running and i == last)
            for i, turn in enumerate(self._turns)
        ]

    @property
    def pending_question(self) -> Question | None:
        if not self._turns or self._turns[-1].role != "assistant":
            return None
        return self._turns[-1].question

    @classmethod
    def _parse(cls, messages: Sequence[ModelMessage]) -> list[_Turn]:
        turns: list[_Turn] = []
        calls: dict[str, _RawCall] = {}
        current: _Turn | None = None
        for index, message in enumerate(messages):
            if isinstance(message, ModelRequest):
                for part in message.parts:
                    if isinstance(part, UserPromptPart) and isinstance(part.content, str):
                        turns.append(_Turn(f"m{index}", "user", [part.content]))
                        current = None
                    elif isinstance(part, ToolReturnPart) and part.tool_call_id in calls:
                        calls[part.tool_call_id].finished = part.outcome == "success"
                continue
            for part in message.parts:
                if not isinstance(part, TextPart | ToolCallPart):
                    continue
                if isinstance(part, TextPart) and not part.content:
                    continue
                if current is None:
                    current = _Turn(f"m{index}", "assistant")
                    turns.append(current)
                if isinstance(part, TextPart):
                    current.texts.append(part.content)
                    continue
                call = _RawCall(part.tool_call_id, part.tool_name, cls._arguments_of(part))
                calls[call.id] = call
                current.calls.append(call)
        return turns

    @staticmethod
    def _arguments_of(call: ToolCallPart) -> dict[str, object]:
        try:
            return call.args_as_dict(raise_if_invalid=True)
        except (ValueError, AssertionError):
            return {}
