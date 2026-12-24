from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)

from decks.agents import ProjectContext
from decks.agents.models import StreamEvent
from decks.api.chat.deps import get_runner

QUESTION_ARGS = {
    "question": "Who is the deck for?",
    "options": ["Students", "ML engineers"],
    "allow_multiple": False,
    "free_text": True,
}
SVG = "<svg xmlns='http://www.w3.org/2000/svg'>" + "<path d='M0 0'/>" * 50 + "</svg>"


class ScriptedRunner:
    def __init__(self, events: list[StreamEvent]) -> None:
        self.events = events
        self.queries: list[str] = []

    async def start(self, query: str, context: ProjectContext) -> AsyncIterator[StreamEvent]:
        self.queries.append(query)
        return self._yield()

    async def _yield(self) -> AsyncIterator[StreamEvent]:
        for event in self.events:
            yield event


def user(text: str) -> ModelMessage:
    return ModelRequest(parts=[UserPromptPart(text)])


def call(call_id: str, name: str, arguments: dict[str, object] | str) -> ModelMessage:
    return ModelResponse(parts=[ToolCallPart(name, arguments, tool_call_id=call_id)])


def output(call_id: str, text: str) -> ModelMessage:
    return ModelRequest(parts=[ToolReturnPart("tool", text, tool_call_id=call_id)])


def assistant(text: str) -> ModelMessage:
    return ModelResponse(parts=[TextPart(text)])


@pytest.fixture
async def project(client: AsyncClient) -> str:
    response = await client.post("/api/v1/projects", json={"name": "Demo"})
    return response.json()["id"]


@pytest.fixture
def runner(app: FastAPI) -> ScriptedRunner:
    scripted = ScriptedRunner([])
    app.dependency_overrides[get_runner] = lambda: scripted
    return scripted
