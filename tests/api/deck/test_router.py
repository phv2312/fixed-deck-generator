import inspect

from fastapi.routing import APIRoute
from httpx import AsyncClient

from decks.api.deck import router as deck_router
from decks.models.upload import UploadManifest
from decks.repos import Repos
from tests.api.deck.conftest import section


def test_every_route_is_documented() -> None:
    for route in deck_router.router.routes:
        assert isinstance(route, APIRoute)
        docstring = inspect.cleandoc(route.endpoint.__doc__ or "")
        assert route.summary, route.path
        assert route.description, route.path
        assert route.description != docstring, route.path
        assert route.responses, route.path


async def test_read_gives_the_revision_theme_and_slide_ids(client: AsyncClient, base: str) -> None:
    body = (await client.get(base)).json()
    assert body == {"revision": 1, "theme": "green", "slides": [{"id": "s1"}, {"id": "s2"}]}


async def test_read_without_deck_is_404(client: AsyncClient) -> None:
    created = (await client.post("/api/v1/projects", json={"name": "Empty"})).json()
    response = await client.get(f"/api/v1/projects/{created['id']}/deck")
    assert (response.status_code, response.json()["code"]) == (404, "DeckMissingError")


async def test_html_is_a_full_page_with_the_page_number(client: AsyncClient, base: str) -> None:
    response = await client.get(base + "/slides/1/html")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Slide 2" in response.text
    assert '<div class="pn">2</div>' in response.text
    assert response.headers["etag"] == '"1-1"'


async def test_html_answers_304_for_a_known_etag(client: AsyncClient, base: str) -> None:
    response = await client.get(base + "/slides/0/html", headers={"If-None-Match": '"1-0"'})
    assert (response.status_code, response.content) == (304, b"")
    other = await client.get(base + "/slides/0/html", headers={"If-None-Match": '"1-1"'})
    assert other.status_code == 200


async def test_html_inlines_an_uploaded_picture(
    client: AsyncClient, base: str, repos: Repos
) -> None:
    deck = await repos.deck.get()
    html = '<section class="slide"><img src="assets/u1.png" alt=""></section>'
    await repos.deck.save(deck.with_slide(0, deck.slides[0].model_copy(update={"html": html})))
    manifest = UploadManifest(
        id="u1", path="assets/u1.png", alt="a", name="a.png", mime="image/png", width=1, height=1
    )
    await repos.assets.save_upload(manifest, b"png")
    text = (await client.get(base + "/slides/0/html")).text
    assert 'src="data:image/png;base64,' in text


async def test_html_of_a_missing_slide_is_404(client: AsyncClient, base: str) -> None:
    response = await client.get(base + "/slides/9/html")
    assert (response.status_code, response.json()["code"]) == (404, "SlideIndexNotFoundError")


async def test_save_replaces_the_slide_and_bumps_the_revision(
    client: AsyncClient, base: str, repos: Repos
) -> None:
    new = section("Changed") + ""
    page = '<div class="pn">1</div></section>'
    response = await client.put(
        base + "/slides/0", json={"html": new.replace("</section>", page), "base_revision": 1}
    )
    assert response.status_code == 200
    assert response.json()["revision"] == 2
    saved = (await repos.deck.get()).slides[0]
    assert saved.html == new  # the page number box is not saved
    assert saved.edited  # a rebuild leaves it
    assert "Changed" in (await client.get(base + "/slides/0/html")).text


async def test_save_with_a_stale_revision_is_409(client: AsyncClient, base: str) -> None:
    response = await client.put(base + "/slides/0", json={"html": section("x"), "base_revision": 0})
    assert (response.status_code, response.json()["code"]) == (409, "StaleDeckRevisionError")


async def test_save_refuses_a_page_without_a_section(
    client: AsyncClient, base: str, repos: Repos
) -> None:
    response = await client.put(
        base + "/slides/0", json={"html": "no section here", "base_revision": 1}
    )
    assert (response.status_code, response.json()["code"]) == (422, "SlideParseError")
    assert (await repos.deck.get()).revision == 1


async def test_save_refuses_an_unknown_slide(client: AsyncClient, base: str) -> None:
    response = await client.put(base + "/slides/5", json={"html": section("x"), "base_revision": 1})
    assert (response.status_code, response.json()["code"]) == (404, "SlideIndexNotFoundError")


async def test_preview_is_a_page_of_a_slide_that_is_not_saved(
    client: AsyncClient, base: str
) -> None:
    html = '<section class="slide"><h1>Draft</h1></section>'
    response = await client.post(base + "/slides/preview", json={"html": html, "number": 3})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Draft" in response.text
    assert '<div class="pn">3</div>' in response.text
    assert (await client.get(base)).json()["revision"] == 1


async def test_preview_refuses_html_with_no_section(client: AsyncClient, base: str) -> None:
    response = await client.post(base + "/slides/preview", json={"html": "<p>x</p>"})
    assert (response.status_code, response.json()["code"]) == (422, "SlideParseError")


async def test_preview_of_an_unknown_project_is_404(client: AsyncClient) -> None:
    url = "/api/v1/projects/nope/deck/slides/preview"
    response = await client.post(url, json={"html": '<section class="slide"></section>'})
    assert (response.status_code, response.json()["code"]) == (404, "ProjectNotFoundError")
