import inspect
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.agents.models import Done, StreamEvent
from decks.api.chat.deps import get_runner
from decks.api.usage import router as usage
from decks.container import Container
from decks.models.usage import TokenUsage
from decks.settings import Settings


class IdleRunner:
    async def start(self, query: str, context: object) -> AsyncIterator[StreamEvent]:
        return self._yield()

    async def _yield(self) -> AsyncIterator[StreamEvent]:
        yield Done()


async def create(client: AsyncClient) -> str:
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


async def spend(app: FastAPI, project_id: str, tokens: int) -> None:
    container: Container = app.state.container
    repos = await container.repositories.for_project(project_id)
    await repos.usage.add(TokenUsage(input=tokens, cached_input=tokens // 2, requests=1))


async def test_a_new_project_has_the_default_budget(
    client: AsyncClient, settings: Settings
) -> None:
    project_id = await create(client)
    body = (await client.get(f"/api/v1/projects/{project_id}/usage")).json()
    assert body["budget"] == settings.token_budget == 512_000
    assert body["total"] == 0
    assert body["percent"] == 0
    assert body["exceeded"] is False


async def test_read_shows_used_cached_and_remaining(client: AsyncClient, app: FastAPI) -> None:
    project_id = await create(client)
    await spend(app, project_id, 128_000)
    body = (await client.get(f"/api/v1/projects/{project_id}/usage")).json()
    assert body["input"] == 128_000
    assert body["cached_input"] == 64_000
    assert body["remaining"] == 384_000
    assert body["percent"] == 25.0


async def test_the_budget_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    monkeypatch.setenv("DECKS_TOKEN_BUDGET", "1000")
    assert Settings(_env_file=None).token_budget == 1000


async def test_update_budget_changes_one_project(client: AsyncClient) -> None:
    first, second = await create(client), await create(client)
    response = await client.put(f"/api/v1/projects/{first}/usage/budget", json={"budget": 2_000})
    assert response.status_code == 200
    assert response.json()["budget"] == 2_000
    assert (await client.get(f"/api/v1/projects/{second}/usage")).json()["budget"] == 512_000


@pytest.mark.parametrize("budget", [0, -5, "many"])
async def test_update_budget_rejects_a_bad_value(client: AsyncClient, budget: object) -> None:
    project_id = await create(client)
    response = await client.put(
        f"/api/v1/projects/{project_id}/usage/budget", json={"budget": budget}
    )
    assert response.status_code == 422


async def test_unknown_project_is_404(client: AsyncClient) -> None:
    response = await client.get("/api/v1/projects/missing/usage")
    assert response.status_code == 404
    assert response.json()["code"] == "ProjectNotFoundError"


async def test_a_project_at_its_budget_cannot_start_a_chat_turn(
    client: AsyncClient, app: FastAPI
) -> None:
    app.dependency_overrides[get_runner] = lambda: IdleRunner()
    project_id = await create(client)
    await client.put(f"/api/v1/projects/{project_id}/usage/budget", json={"budget": 100})
    await spend(app, project_id, 100)
    response = await client.post(f"/api/v1/projects/{project_id}/chat", json={"message": "hi"})
    assert response.status_code == 409
    assert response.json()["code"] == "TokenBudgetExceededError"


async def test_raising_the_budget_unblocks_the_chat(client: AsyncClient, app: FastAPI) -> None:
    app.dependency_overrides[get_runner] = lambda: IdleRunner()
    project_id = await create(client)
    await client.put(f"/api/v1/projects/{project_id}/usage/budget", json={"budget": 100})
    await spend(app, project_id, 100)
    await client.put(f"/api/v1/projects/{project_id}/usage/budget", json={"budget": 1_000})
    response = await client.post(f"/api/v1/projects/{project_id}/chat", json={"message": "hi"})
    assert response.status_code == 200


def test_every_route_is_documented() -> None:
    for route in usage.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary
        assert route.description
        assert route.responses
        assert inspect.iscoroutinefunction(route.endpoint)
