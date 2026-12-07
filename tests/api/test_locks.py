import asyncio

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

ELEMENT = "/deck/slides/0/elements/s1e1"
WRITES = [
    ("POST", "/chat", {"message": "hi"}),
    ("POST", "/deck/slides/0/elements", {"kind": "text"}),
    ("PATCH", ELEMENT, {"changes": {"text": "x"}}),
    ("DELETE", ELEMENT, None),
    ("POST", ELEMENT + "/duplicate", {}),
    ("POST", ELEMENT + "/order", {"move": "front"}),
    ("POST", ELEMENT + "/ai-edit", {"instruction": "shorter"}),
    ("POST", "/plan/approve", None),
    ("DELETE", "", None),
]


async def create(client: AsyncClient) -> str:
    """Create a project through the API and return its id."""
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


@pytest.mark.parametrize(("method", "path", "body"), WRITES)
async def test_write_on_a_locked_project_is_409(
    client: AsyncClient, app: FastAPI, method: str, path: str, body: dict[str, object] | None
) -> None:
    """Test that each write endpoint rejects a project that another request holds."""
    project_id = await create(client)
    lock: asyncio.Lock = app.state.project_locks[project_id]
    async with lock:
        response = await client.request(method, f"/api/v1/projects/{project_id}{path}", json=body)
    assert response.status_code == 409
    assert response.json()["code"] == "TurnInProgressError"


async def test_lock_does_not_block_reads_or_other_projects(
    client: AsyncClient, app: FastAPI
) -> None:
    """Test that a held lock stops writes of its own project only."""
    held, other = await create(client), await create(client)
    lock: asyncio.Lock = app.state.project_locks[held]
    async with lock:
        assert (await client.get(f"/api/v1/projects/{held}")).status_code == 200
        assert (await client.delete(f"/api/v1/projects/{other}")).status_code == 204
    assert (await client.delete(f"/api/v1/projects/{held}")).status_code == 204
