import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Literal

from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputItem,
    ResponseOutputMessage,
    ResponseOutputText,
)
from pydantic import BaseModel

from decks.agents.engine import AgentSpec, Engine, ModelAnswer, ModelReply, TurnStep, TurnStream
from decks.models.chat import Item, Session
from decks.models.usage import TokenUsage

type Role = Literal["deck", "writer"]


class TapeEntry(BaseModel):
    """One model call of a recorded session."""

    role: Role
    user: str | None  # the message of the user that the call answers, or None
    output: list[ResponseOutputItem]

    @classmethod
    def of(
        cls, role: Role, sent: str | list[Item], output: list[ResponseOutputItem]
    ) -> "TapeEntry":
        last: Any = None if isinstance(sent, str) or not sent else sent[-1]
        said = last.get("content") if last and last.get("role") == "user" else None
        return cls(role=role, user=said if isinstance(said, str) else None, output=output)

    @classmethod
    def load(cls, path: Path) -> list["TapeEntry"]:
        lines = path.read_text(encoding="utf-8").splitlines()
        return [cls.model_validate_json(line) for line in lines if line]

    @property
    def text(self) -> str:
        """The text of the answer."""
        messages = [m for m in self.output if isinstance(m, ResponseOutputMessage)]
        parts = [p for m in messages for p in m.content]
        return "".join(p.text for p in parts if isinstance(p, ResponseOutputText))

    async def append_to(self, path: Path) -> None:
        await asyncio.to_thread(self._write, path, self.model_dump_json())

    @staticmethod
    def _write(path: Path, line: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as tape:
            tape.write(line + "\n")


class RecordingEngine(Engine):
    """``engine``, which writes each answer of the model to the tape at ``path``."""

    def __init__(self, engine: Engine, role: Role, path: Path) -> None:
        self._engine = engine
        self._role = role
        self._path = path

    @property
    def history_limit(self) -> int | None:
        return self._engine.history_limit

    @property
    def prompt_cache_seconds(self) -> float:
        return self._engine.prompt_cache_seconds

    async def ask(self, agent: AgentSpec[None], items: str | list[Item]) -> ModelAnswer:
        answer = await self._engine.ask(agent, items)
        reply = self.message(str(answer.history[-1]["content"]))
        await TapeEntry.of(self._role, items, [reply]).append_to(self._path)
        return answer

    def stream[ContextT](
        self,
        agent: AgentSpec[ContextT],
        turn: list[Item],
        *,
        context: ContextT,
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        stream = self._engine.stream(
            agent, turn, context=context, session=session, max_turns=max_turns
        )
        return RecordingStream(stream, turn, self._role, self._path)

    @staticmethod
    def message(text: str) -> ResponseOutputMessage:
        content = ResponseOutputText(type="output_text", text=text, annotations=[])
        return ResponseOutputMessage(
            id="msg", type="message", role="assistant", status="completed", content=[content]
        )


class RecordingStream(TurnStream):
    """``stream``, which writes each answer of its turn to the tape at ``path``."""

    def __init__(self, stream: TurnStream, turn: list[Item], role: Role, path: Path) -> None:
        self._stream = stream
        self._sent = turn  # what the first answer of the turn answers
        self._role = role
        self._path = path

    async def steps(self) -> AsyncIterator[TurnStep]:
        async for step in self._stream.steps():
            if step.reply is not None:
                await self._record(step.reply)
            yield step

    @property
    def usage(self) -> TokenUsage:
        return self._stream.usage

    @property
    def reply(self) -> str:
        return self._stream.reply

    async def cancel(self) -> None:
        await self._stream.cancel()

    async def _record(self, reply: ModelReply) -> None:
        output: list[ResponseOutputItem] = []
        if reply.text:
            output.append(RecordingEngine.message(reply.text))
        output += [
            ResponseFunctionToolCall(
                type="function_call", call_id=c.call_id, name=c.name, arguments=c.arguments
            )
            for c in reply.calls
        ]
        # A later answer of the turn answers its tools, not a message.
        sent, self._sent = self._sent, []
        await TapeEntry.of(self._role, sent, output).append_to(self._path)
