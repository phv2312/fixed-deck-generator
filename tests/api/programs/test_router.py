import asyncio
import inspect

from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message
from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.programs import router as programs
from decks.container import Container
from decks.jobs.repos import ProgramRepository
from tests.programs.conftest import TRUSTED


def fake(app: FastAPI, *replies: str) -> ScriptedModel:
    """Give the container a fake model and the runner of the tests."""
    container: Container = app.state.container
    model = ScriptedModel([[assistant_message(r)] for r in replies])
    container.__dict__["run_config"] = RunConfig(model=model, tracing_disabled=True)
    container.programs._runner = TRUSTED
    return model


async def create(client: AsyncClient) -> str:
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


async def read_until(client: AsyncClient, path: str, status: str) -> dict[str, object]:
    async with asyncio.timeout(10):
        while (body := (await client.get(path)).json())["status"] != status:
            await asyncio.sleep(0.01)
    return body


async def test_a_program_is_started_asks_and_ends(client: AsyncClient, app: FastAPI) -> None:
    fake(app, "result = [ask(str(i)) for i in range(21)]", *["x"] * 21)
    project_id = await create(client)
    base = f"/api/v1/projects/{project_id}"
    assert (await client.get(f"{base}/program")).json() is None

    started = await client.post(f"{base}/program", json={"goal": "Check the figures"})
    second = await client.post(f"{base}/program", json={"goal": "Another"})
    waiting = await read_until(client, f"{base}/program", "waiting")
    [question] = (await client.get(f"{base}/questions")).json()["questions"]
    await client.post(f"{base}/questions/{question['id']}/answer", json={"answer": "Chạy tiếp"})
    done = await read_until(client, f"{base}/program", "done")

    assert (started.status_code, started.json()["status"]) == (201, "writing")
    assert (second.status_code, second.json()["code"]) == (409, "ProgramRunningError")
    assert (waiting["calls"], waiting["bound"]) == (20, 20)
    assert (done["calls"], done["bound"], done["result"][:1]) == (21, 40, "[")


async def test_a_program_is_cancelled(client: AsyncClient, app: FastAPI) -> None:
    fake(app, "import time\ntime.sleep(20)")
    project_id = await create(client)
    base = f"/api/v1/projects/{project_id}/program"
    await client.post(base, json={"goal": "Wait"})

    cancelled = await client.post(f"{base}/cancel")

    assert (cancelled.status_code, cancelled.json()["status"]) == (200, "cancelled")


async def test_a_server_without_a_sandbox_refuses_a_program(
    client: AsyncClient, app: FastAPI
) -> None:
    app.state.container.programs._runner = None
    project_id = await create(client)

    response = await client.post(f"/api/v1/projects/{project_id}/program", json={"goal": "x"})

    assert (response.status_code, response.json()["code"]) == (409, "ProgramsUnavailableError")


async def test_a_delete_of_the_project_cancels_its_program(
    client: AsyncClient, app: FastAPI
) -> None:
    fake(app, "import time\ntime.sleep(20)")
    container: Container = app.state.container
    project_id = await create(client)
    await client.post(f"/api/v1/projects/{project_id}/program", json={"goal": "Wait"})

    deleted = await client.delete(f"/api/v1/projects/{project_id}")

    assert deleted.status_code == 204
    store = ProgramRepository(container.settings.projects_root / "runs.db")
    program = await store.latest(project_id)
    assert program is not None and program.status == "cancelled"
    assert await store.active() == []  # nothing for a restart to go on with
    assert all(task.done() for task in container.programs._tasks.values())


def test_every_route_is_documented() -> None:
    for route in programs.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary
        assert route.description
        assert route.responses
        assert inspect.iscoroutinefunction(route.endpoint)
