import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from decks.agents.models import Question

QUESTION_TOOL = "ask_user_question"

type Item = Mapping[str, object]
type ToolStatus = Literal["running", "done", "error"]
type Role = Literal["user", "assistant"]


class ToolCall(BaseModel):
    """One tool call of an assistant turn."""

    id: str
    name: str
    status: ToolStatus
    duration_ms: int | None = Field(
        default=None, description="Not stored in chat.json, so it is always None for now."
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
    """The chat of a project as the UI shows it, read from the items of chat.json.

    chat.json holds the items of the model conversation. A user item starts a user message. The
    function calls, their outputs and the text items that follow it make one assistant message.
    Reasoning is skipped.
    """

    def __init__(self, items: Sequence[Item], *, running: bool = False) -> None:
        self._running = running
        self._turns = self._parse(items)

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
    def _parse(cls, items: Sequence[Item]) -> list[_Turn]:
        turns: list[_Turn] = []
        calls: dict[str, _RawCall] = {}
        current: _Turn | None = None
        for index, item in enumerate(items):
            kind, role = item.get("type"), item.get("role")
            if role == "user":
                turns.append(_Turn(f"m{index}", "user", [cls._text_of(item.get("content"))]))
                current = None
                continue
            if role == "developer":  # the state of the deck: a turn without a user message
                current = None
                continue
            if kind not in ("function_call", "function_call_output") and role != "assistant":
                continue
            if current is None:
                current = _Turn(f"m{index}", "assistant")
                turns.append(current)
            if kind == "function_call":
                call = _RawCall(
                    id=str(item.get("call_id", "")),
                    name=str(item.get("name", "")),
                    arguments=cls._arguments_of(item.get("arguments")),
                )
                calls[call.id] = call
                current.calls.append(call)
            elif kind == "function_call_output":
                matching = calls.get(str(item.get("call_id", "")))
                if matching is not None:
                    matching.finished = True
            elif text := cls._text_of(item.get("content")):
                current.texts.append(text)
        return turns

    @staticmethod
    def _text_of(content: object) -> str:
        if isinstance(content, str):
            return content
        if not isinstance(content, list):
            return ""
        parts = [p.get("text") for p in content if isinstance(p, dict)]
        return "".join(part for part in parts if isinstance(part, str))

    @staticmethod
    def _arguments_of(arguments: object) -> dict[str, object]:
        if not isinstance(arguments, str):
            return {}
        try:
            parsed = json.loads(arguments)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
