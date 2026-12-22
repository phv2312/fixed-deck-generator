import inspect
from dataclasses import replace
from io import BytesIO

import pytest
from agents.testing import ScriptedModel, assistant_message
from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient, Response
from PIL import Image

from decks.agents.engine.openai_engine import OpenAIEngine
from decks.agents.upload.factories import build_describe_agent
from decks.agents.upload.services import ImageDescriber
from decks.api.uploads import router as uploads_router
from decks.api.uploads.deps import get_upload_service
from decks.api.uploads.models import UploadLimits
from decks.api.uploads.services import UploadService
from decks.container import Container
from decks.models.usage import TokenUsage
from decks.settings import Settings


def picture(fmt: str = "PNG", size: tuple[int, int] = (40, 20), **save: object) -> bytes:
    out = BytesIO()
    Image.new("RGB", size, "red").save(out, fmt, **save)  # ty: ignore[invalid-argument-type]
    return out.getvalue()


def use_model(app: FastAPI, *replies: str) -> None:
    container: Container = app.state.container
    model = ScriptedModel([[assistant_message(reply)] for reply in replies])
    config = replace(container.run_config, model=model, tracing_disabled=True)
    describer = ImageDescriber(build_describe_agent(), OpenAIEngine(config))
    app.dependency_overrides[get_upload_service] = lambda: UploadService(
        container.repositories,
        describer,
        UploadLimits(container.settings.upload_max_bytes, container.settings.upload_max_count),
    )


async def make_project(client: AsyncClient) -> str:
    return (await client.post("/api/v1/projects", json={"name": "Demo"})).json()["id"]


async def upload(
    client: AsyncClient, project_id: str, data: bytes, name: str = "shot.png"
) -> Response:
    files = {"file": (name, data, "application/octet-stream")}
    return await client.post(f"/api/v1/projects/{project_id}/uploads", files=files)


async def test_upload_is_described_listed_and_served(app: FastAPI, client: AsyncClient) -> None:
    use_model(app, "A red\nbox", "Second")
    project_id = await make_project(client)

    first = await upload(client, project_id, picture(), "../../etc/shot.png")
    second = await upload(client, project_id, picture("JPEG"), "photo.jpg")

    assert first.status_code == 201
    assert first.json() | {"url": ""} == {
        "id": "u1",
        "name": "shot.png",
        "alt": "A red box",
        "mime": "image/png",
        "width": 40,
        "height": 20,
        "url": "",
    }
    assert second.json()["id"] == "u2"
    listed = (await client.get(f"/api/v1/projects/{project_id}/uploads")).json()
    assert [item["id"] for item in listed["items"]] == ["u1", "u2"]
    content = await client.get(second.json()["url"])
    assert content.headers["content-type"] == "image/jpeg"
    assert content.headers["x-content-type-options"] == "nosniff"


async def test_the_file_name_replaces_a_failed_description(
    app: FastAPI, client: AsyncClient
) -> None:
    use_model(app)  # no scripted reply: the model call fails
    project_id = await make_project(client)

    response = await upload(client, project_id, picture(), "chart.png")

    assert response.status_code == 201
    assert response.json()["alt"] == "chart.png"


async def test_metadata_is_removed_and_a_large_picture_shrinks(
    app: FastAPI, client: AsyncClient
) -> None:
    use_model(app, "photo")
    project_id = await make_project(client)
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees
    exif[0x010E] = "secret place"
    data = picture("JPEG", (3000, 1000), exif=exif)

    body = (await upload(client, project_id, data)).json()
    stored = (await client.get(body["url"])).content

    assert (body["width"], body["height"]) == (640, 1920)
    assert b"secret place" not in stored
    assert not Image.open(BytesIO(stored)).getexif()


@pytest.mark.parametrize(
    "data",
    [b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"not a picture", picture("GIF"), b""],
    ids=["svg", "text", "gif", "empty"],
)
async def test_other_content_is_refused(client: AsyncClient, data: bytes) -> None:
    project_id = await make_project(client)

    response = await upload(client, project_id, data)

    assert response.status_code == 422
    assert response.json()["code"] == "UnsupportedMediaError"


async def test_too_many_pixels_are_refused(client: AsyncClient) -> None:
    project_id = await make_project(client)
    out = BytesIO()
    Image.new("1", (8000, 6000)).save(out, "PNG")

    response = await upload(client, project_id, out.getvalue())

    assert response.json()["code"] == "UnsupportedMediaError"


async def test_size_and_count_limits(app: FastAPI, client: AsyncClient, settings: Settings) -> None:
    use_model(app, "one")
    project_id = await make_project(client)
    settings.upload_max_count = 1
    settings.upload_max_bytes = 500

    large = await upload(client, project_id, b"x" * 501)
    first = await upload(client, project_id, picture())
    second = await upload(client, project_id, picture())

    assert (large.status_code, large.json()["code"]) == (413, "UploadTooLargeError")
    assert first.status_code == 201
    assert (second.status_code, second.json()["code"]) == (409, "UploadLimitError")


async def test_unknown_picture_and_project_are_404(client: AsyncClient) -> None:
    project_id = await make_project(client)

    missing = await client.get(f"/api/v1/projects/{project_id}/uploads/u9/content")
    nobody = await upload(client, "nope", picture())

    assert missing.json()["code"] == "UploadNotFoundError"
    assert nobody.json()["code"] == "ProjectNotFoundError"


def test_every_route_is_documented() -> None:
    for route in uploads_router.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary, route.path
        assert route.description != inspect.cleandoc(route.endpoint.__doc__ or ""), route.path
        assert route.responses, route.path


async def test_upload_counts_the_description_and_a_used_up_project_skips_it(
    app: FastAPI, client: AsyncClient
) -> None:
    use_model(app, "A red box", "never asked")
    project_id = await make_project(client)
    repos = await app.state.container.repositories.for_project(project_id)

    first = await upload(client, project_id, picture(), "a.png")
    assert first.json()["alt"] == "A red box"
    assert (await repos.usage.get()).used.requests == 1  # the description was one model call

    await repos.usage.set_budget(10)
    await repos.usage.add(TokenUsage(input=10, requests=1))
    second = await upload(client, project_id, picture(), "b.png")

    assert second.status_code == 201
    assert second.json()["alt"] == "b.png"
