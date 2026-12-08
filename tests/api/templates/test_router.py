import inspect

from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.templates import router as templates_router

URL = "/api/v1/templates"


async def test_list_is_sorted_and_paged(client: AsyncClient) -> None:
    body = (await client.get(URL, params={"limit": 100})).json()
    keys = [(t["family"], t["id"]) for t in body["items"]]
    assert body["total"] == len(keys) >= 43
    assert keys == sorted(keys)
    page = (await client.get(URL, params={"limit": 2, "offset": 1})).json()
    assert [t["id"] for t in page["items"]] == [k[1] for k in keys[1:3]]


async def test_list_filters_by_family_and_text(client: AsyncClient) -> None:
    body = (await client.get(URL, params={"family": "body", "q": "TABLE"})).json()
    assert "table" in [t["id"] for t in body["items"]]
    assert {t["family"] for t in body["items"]} == {"body"}


async def test_preview_has_an_etag_per_theme(client: AsyncClient) -> None:
    first = await client.get(f"{URL}/table/html")
    etag = first.headers["ETag"]
    assert first.status_code == 200
    assert "Option B" in first.text
    again = await client.get(f"{URL}/table/html", headers={"If-None-Match": etag})
    assert again.status_code == 304
    orange = await client.get(f"{URL}/table/html", params={"theme": "orange"})
    assert orange.headers["ETag"] != etag


async def test_unknown_template_is_404(client: AsyncClient) -> None:
    response = await client.get(f"{URL}/nope/html")
    assert response.status_code == 404
    assert response.json()["code"] == "TemplateNotFoundError"


def test_every_route_is_documented() -> None:
    for route in templates_router.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary, route.path
        assert route.description != inspect.cleandoc(route.endpoint.__doc__ or ""), route.path
        assert route.responses, route.path
