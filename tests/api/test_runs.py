import inspect

from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.runs import router as runs
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.models.slides import Deck, Slide


async def create(client: AsyncClient) -> str:
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


async def test_the_run_lists_the_plan_slides_and_their_html(
    client: AsyncClient, app: FastAPI
) -> None:
    project_id = await create(client)
    repos = await app.state.container.repositories.for_project(project_id)
    slides = [
        PlannedSlide(id=i, purpose="x", title=i, content=ContentBlock()) for i in ("p1", "p2")
    ]
    await repos.plan.save(Plan(slides=slides))
    await repos.deck.save(Deck(theme="green", slides=[Slide(id="p1", html="<section></section>")]))

    for method, path in (("GET", "/run"), ("POST", "/run/cancel")):
        response = await client.request(method, f"/api/v1/projects/{project_id}{path}")
        assert response.json() == {
            "running": 0,
            "slides": [
                {"slide_id": "p1", "html": "<section></section>"},
                {"slide_id": "p2", "html": None},
            ],
        }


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
