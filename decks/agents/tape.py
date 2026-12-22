import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Literal, cast

from agents import AgentOutputSchemaBase, Handoff, Model, ModelSettings, ModelTracing, Tool
from agents.items import ModelResponse, TResponseInputItem, TResponseStreamEvent
from agents.retry import ModelRetryAdvice, ModelRetryAdviceRequest
from openai.types.responses import (
    ResponseCompletedEvent,
    ResponseOutputItem,
    ResponseOutputMessage,
    ResponseOutputText,
)
from openai.types.responses.response_prompt_param import ResponsePromptParam
from pydantic import BaseModel

from decks.agents.engine import AgentSpec, Engine, ModelAnswer, TurnStream
from decks.models.chat import Item, Session

type Role = Literal["deck", "writer"]


class TapeEntry(BaseModel):
    """One model call of a recorded session."""

    role: Role
    user: str | None  # the message of the user that the call answers, or None
    output: list[ResponseOutputItem]

    @classmethod
    def of(
        cls, role: Role, sent: str | list[TResponseInputItem], output: list[ResponseOutputItem]
    ) -> "TapeEntry":
        last: Any = None if isinstance(sent, str) else sent[-1]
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


class RecordingModel(Model):
    """Answer with ``model``, and write each answer to the tape at ``path``."""

    def __init__(self, model: Model, role: Role, path: Path) -> None:
        self._model = model
        self._role = role
        self._path = path

    async def get_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff],
        tracing: ModelTracing,
        *,
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
    ) -> ModelResponse:
        response = await self._model.get_response(
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            previous_response_id=previous_response_id,
            conversation_id=conversation_id,
            prompt=prompt,
        )
        await self._record(input, response.output)
        return response

    async def stream_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff],
        tracing: ModelTracing,
        *,
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
    ) -> AsyncIterator[TResponseStreamEvent]:
        stream = self._model.stream_response(
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            previous_response_id=previous_response_id,
            conversation_id=conversation_id,
            prompt=prompt,
        )
        async for event in stream:
            if isinstance(event, ResponseCompletedEvent):
                await self._record(input, event.response.output)
            yield event

    def get_retry_advice(self, request: ModelRetryAdviceRequest) -> ModelRetryAdvice | None:
        return self._model.get_retry_advice(request)

    async def close(self) -> None:
        await self._model.close()

    async def _record(
        self, sent: str | list[TResponseInputItem], output: list[ResponseOutputItem]
    ) -> None:
        await TapeEntry.of(self._role, sent, output).append_to(self._path)


class RecordingEngine(Engine):
    """``engine``, which writes each answer of ``ask`` to the tape at ``path``."""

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
        sent = cast(str | list[TResponseInputItem], items)
        reply = self._message(str(answer.history[-1]["content"]))
        await TapeEntry.of(self._role, sent, [reply]).append_to(self._path)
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
        return self._engine.stream(
            agent, turn, context=context, session=session, max_turns=max_turns
        )

    @staticmethod
    def _message(text: str) -> ResponseOutputMessage:
        content = ResponseOutputText(type="output_text", text=text, annotations=[])
        return ResponseOutputMessage(
            id="msg", type="message", role="assistant", status="completed", content=[content]
        )
