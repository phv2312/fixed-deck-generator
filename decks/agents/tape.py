"""Record what a model answered in a real session, so that an eval can play it back.

A tape has one JSON line for each model call: the role of the model, the message of the user
that the call answers, if it got one, and the output. The replay is in ``tests/evals/``.
"""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Literal

from agents import AgentOutputSchemaBase, Handoff, Model, ModelSettings, ModelTracing, Tool
from agents.items import ModelResponse, TResponseInputItem, TResponseStreamEvent
from agents.retry import ModelRetryAdvice, ModelRetryAdviceRequest
from openai.types.responses import ResponseCompletedEvent, ResponseOutputItem
from openai.types.responses.response_prompt_param import ResponsePromptParam
from pydantic import BaseModel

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
        line = TapeEntry.of(self._role, sent, output).model_dump_json()
        await asyncio.to_thread(self._append, line)

    def _append(self, line: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as tape:
            tape.write(line + "\n")
