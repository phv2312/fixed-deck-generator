import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from decks.api.main import create_app
from decks.container import Container
from decks.settings import Settings


@asynccontextmanager
async def running_app(settings: Settings) -> AsyncGenerator[tuple[FastAPI, AsyncClient]]:
    app = create_app(settings=settings)
    async with Container(settings) as container:
        app.state.container = container
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test", timeout=None) as http:
            yield app, http


async def chat(client: AsyncClient, project: str, message: str) -> str:
    response = await client.post(f"{project}/chat", json={"message": message})
    assert response.status_code == 200, response.text
    assert "event: error" not in response.text, response.text
    return response.text


async def writers_done(client: AsyncClient, project: str, *, timeout: float) -> None:
    async with asyncio.timeout(timeout):
        while (await client.get(f"{project}/run")).json()["running"]:
            await asyncio.sleep(0.2)
