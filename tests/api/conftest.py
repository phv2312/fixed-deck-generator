from collections.abc import AsyncGenerator, Awaitable, Callable
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic_ai import Conversation
from pydantic_ai.messages import ModelMessage

from decks.api.main import create_app
from decks.container import Container
from decks.models.slides import Deck, Slide
from decks.settings import Settings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://x.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "secret")
    monkeypatch.setenv("AZURE_OPENAI_API_VERSION", "v1")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "gpt")
    monkeypatch.setenv("DECKS_PROJECTS_ROOT", str(tmp_path / "projects"))
    return Settings(_env_file=None)


@pytest.fixture
async def app(settings: Settings) -> AsyncGenerator[FastAPI]:
    app = create_app(settings=settings)
    async with Container(settings) as container:
        app.state.container = container
        yield app


@pytest.fixture
async def client(app: FastAPI) -> AsyncGenerator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http


@pytest.fixture
def deck() -> Deck:
    slides = [
        Slide(id=f"s{i}", html=f'<section class="slide"><div class="t">Slide {i}</div></section>')
        for i in (1, 2)
    ]
    return Deck(revision=1, theme="green", slides=slides)


@pytest.fixture
def write_chat(app: FastAPI) -> Callable[[str, list[ModelMessage]], Awaitable[None]]:
    container: Container = app.state.container

    async def write(project_id: str, messages: list[ModelMessage]) -> None:
        repos = await container.repositories.for_project(project_id)
        conversation = Conversation(conversation_id=project_id, messages=messages)
        await repos.conversation.save(conversation, scope=project_id)

    return write
