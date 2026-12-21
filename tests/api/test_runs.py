import inspect
from unittest.mock import create_autospec

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.runs import router as runs
from decks.jobs.orchestrator import Orchestrator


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


async def test_a_question_is_listed_and_answered_once(client: AsyncClient, app: FastAPI) -> None:
    project_id = await create(client)
    await app.state.container.jobs.ask(project_id, "Which year?", options=["2025"])
    path = f"/api/v1/projects/{project_id}/questions"

    [question] = (await client.get(path)).json()["questions"]
    app.state.container.__dict__["orchestrator"] = create_autospec(Orchestrator, instance=True)
    answered = await client.post(f"{path}/{question['id']}/answer", json={"answer": "2025"})

    assert (question["text"], question["options"]) == ("Which year?", ["2025"])
    assert answered.json() == {"questions": []}
    app.state.container.orchestrator.schedule.assert_called_once_with(project_id)


async def test_an_unknown_question_is_404(client: AsyncClient) -> None:
    project_id = await create(client)

    response = await client.post(
        f"/api/v1/projects/{project_id}/questions/nope/answer", json={"answer": "x"}
    )

    assert (response.status_code, response.json()["code"]) == (404, "QuestionNotFoundError")


def test_every_route_is_documented() -> None:
    for route in runs.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary
        assert route.description
        assert route.responses
        assert inspect.iscoroutinefunction(route.endpoint)
