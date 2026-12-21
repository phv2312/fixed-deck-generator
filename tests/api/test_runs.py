import inspect

import pytest
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.runs import router as runs


async def create(client: AsyncClient) -> str:
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/run"), ("POST", "/run/cancel"), ("POST", "/run/retry")]
)
async def test_a_project_without_a_run_answers_null(
    client: AsyncClient, method: str, path: str
) -> None:
    project_id = await create(client)

    response = await client.request(method, f"/api/v1/projects/{project_id}{path}")

    assert (response.status_code, response.json()) == (200, None)


async def test_the_run_of_a_missing_project_is_404(client: AsyncClient) -> None:
    response = await client.get("/api/v1/projects/nope/run")

    assert response.status_code == 404


def test_every_route_is_documented() -> None:
    for route in runs.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary
        assert route.description
        assert route.responses
        assert inspect.iscoroutinefunction(route.endpoint)
