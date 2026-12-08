import inspect
from collections.abc import Awaitable, Callable

from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.plan import router as plan_router
from decks.models.build import Phase
from decks.models.plan import ContentBlock, Plan, SlideDraft
from tests.api.chat.conftest import QUESTION_ARGS, call, output

WriteChat = Callable[[str, list[dict[str, object]]], Awaitable[None]]


async def create(client: AsyncClient) -> str:
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


async def save_plan(app: FastAPI, project_id: str, plan: Plan, phase: Phase) -> None:
    repos = await app.state.container.repositories.for_project(project_id)
    await repos.plan.save(plan)
    await repos.project.save_state(
        (await repos.project.load_state()).model_copy(update={"phase": phase})
    )


def complete_plan() -> Plan:
    slide = SlideDraft(
        id="p1",
        kind="title",
        purpose="Open",
        title="Autumn launch",
        content=ContentBlock(summary="What is new.", points=["One", "Two"]),
    )
    return Plan(
        revision=3,
        meta={"audience": "Sales", "slide_count": "2"},
        theme="green",
        slides=[slide],
    )


async def test_plan_of_a_new_project_is_empty(client: AsyncClient) -> None:
    project = await create(client)
    body = (await client.get(f"/api/v1/projects/{project}/plan")).json()
    assert body["phase"] == "draft"
    assert body["slides"] == []
    assert body["missing"] == ["audience", "slide_count", "theme", "slides"]
    assert (body["can_approve"], body["pending_question"]) == (False, None)


async def test_plan_has_meta_and_slides_with_key_info(client: AsyncClient, app: FastAPI) -> None:
    project = await create(client)
    await save_plan(app, project, complete_plan(), "review")
    body = (await client.get(f"/api/v1/projects/{project}/plan")).json()
    assert (body["phase"], body["revision"], body["approved"]) == ("review", 3, False)
    assert body["meta"] == {"audience": "Sales", "slide_count": "2"}
    assert body["missing"] == []
    assert body["can_approve"] is True
    assert body["slides"] == [
        {
            "id": "p1",
            "kind": "title",
            "purpose": "Open",
            "title": "Autumn launch",
            "summary": "What is new.",
            "points": ["One", "Two"],
        }
    ]


async def test_plan_shows_the_pending_question(
    client: AsyncClient, app: FastAPI, write_chat: WriteChat
) -> None:
    project = await create(client)
    await write_chat(
        project,
        [
            {"role": "user", "content": "go"},
            call("c1", "ask_user_question", QUESTION_ARGS),
            output("c1", "q"),
        ],
    )
    asking = (await client.get(f"/api/v1/projects/{project}/plan")).json()
    assert asking["pending_question"]["question"] == "Who is the deck for?"
    await save_plan(app, project, complete_plan(), "generating")
    later = (await client.get(f"/api/v1/projects/{project}/plan")).json()
    assert later["pending_question"] is None


async def test_approve_moves_the_project_to_approved(client: AsyncClient, app: FastAPI) -> None:
    project = await create(client)
    await save_plan(app, project, complete_plan(), "review")
    response = await client.post(f"/api/v1/projects/{project}/plan/approve")
    assert response.status_code == 200
    body = response.json()
    assert (body["approved"], body["phase"], body["can_approve"]) == (True, "approved", False)
    assert (await client.get(f"/api/v1/projects/{project}")).json()["phase"] == "approved"


async def test_approve_without_a_plan_is_409(client: AsyncClient) -> None:
    project = await create(client)
    response = await client.post(f"/api/v1/projects/{project}/plan/approve")
    assert (response.status_code, response.json()["code"]) == (409, "PlanMissingError")


async def test_approve_an_incomplete_plan_is_409(client: AsyncClient, app: FastAPI) -> None:
    project = await create(client)
    await save_plan(
        app,
        project,
        Plan(meta={"audience": "Sales", "slide_count": "2"}, theme="green"),
        "interviewing",
    )
    response = await client.post(f"/api/v1/projects/{project}/plan/approve")
    assert (response.status_code, response.json()["code"]) == (409, "PlanIncompleteError")


async def test_approve_after_the_interview_is_409(client: AsyncClient, app: FastAPI) -> None:
    project = await create(client)
    await save_plan(app, project, complete_plan(), "generated")
    response = await client.post(f"/api/v1/projects/{project}/plan/approve")
    assert (response.status_code, response.json()["code"]) == (409, "PlanLockedError")
    assert (await client.get(f"/api/v1/projects/{project}")).json()["phase"] == "generated"


async def test_unknown_project_is_404(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/projects/missing/plan")).json()[
        "code"
    ] == "ProjectNotFoundError"
    approve = await client.post("/api/v1/projects/missing/plan/approve")
    assert approve.json()["code"] == "ProjectNotFoundError"


def test_every_route_is_documented() -> None:
    for route in plan_router.router.routes:
        assert isinstance(route, APIRoute)
        docstring = inspect.cleandoc(route.endpoint.__doc__ or "")
        assert route.summary, route.path
        assert route.description, route.path
        assert route.description != docstring, route.path
        assert route.responses, route.path
