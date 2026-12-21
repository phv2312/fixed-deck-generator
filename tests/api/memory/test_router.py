import inspect

import pytest
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.memory import router as memory


async def create(client: AsyncClient) -> str:
    project = (await client.post("/api/v1/projects", json={"name": "Demo"})).json()
    return f"/api/v1/projects/{project['id']}"


async def test_directives_and_knowledge_are_stored(client: AsyncClient) -> None:
    project = await create(client)

    directives = {"directives": [" At most 5\nbullets on a slide. "]}
    await client.put(f"{project}/directives", json=directives)
    added = await client.post(f"{project}/knowledge", json={"text": "12 M", "source": "Report"})
    stored = (await client.get(f"{project}/memory")).json()
    removed = await client.delete(f"{project}/knowledge/k1")

    assert added.status_code == 201
    assert stored == {
        "directives": ["At most 5 bullets on a slide."],
        "knowledge": [{"id": "k1", "text": "12 M", "source": "Report"}],
    }
    assert removed.json()["knowledge"] == []
    again = await client.delete(f"{project}/knowledge/k1")
    assert (again.status_code, again.json()["code"]) == (404, "KnowledgeNotFoundError")


@pytest.mark.parametrize("body", [{"text": "12 M"}, {"text": "12 M", "source": "  "}])
async def test_an_entry_without_a_source_is_refused(  # FR-27
    client: AsyncClient, body: dict[str, str]
) -> None:
    project = await create(client)

    response = await client.post(f"{project}/knowledge", json=body)

    assert response.status_code == 422
    assert (await client.get(f"{project}/memory")).json()["knowledge"] == []


def test_every_route_is_documented() -> None:
    for route in memory.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary
        assert route.description
        assert route.responses
        assert inspect.iscoroutinefunction(route.endpoint)
