import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from pytest_mock import MockerFixture

from decks.agents.services.revisions import DeckRevisions
from decks.models.build import BuildState, BuiltSlide
from decks.models.plan import Plan, SlideDraft
from decks.models.slides import Deck
from decks.repos import Repos


@pytest.fixture
async def repos(client: AsyncClient, app: FastAPI, deck: Deck) -> Repos:
    created = (await client.post("/api/v1/projects", json={"name": "Add"})).json()
    repos = await app.state.container.repositories.for_project(created["id"])
    drafts = [SlideDraft(id=s.id, kind=s.kind, purpose="p", title=s.id) for s in deck.slides]
    await repos.plan.save(
        Plan(
            approved=True,
            meta={"audience": "board", "slide_count": "2"},
            theme="green",
            slides=drafts,
        )
    )
    await repos.deck.save(deck)
    built = {d.id: BuiltSlide(content_hash=d.content_hash, revision=1) for d in drafts}
    built["s2"] = built["s2"].model_copy(update={"edited": True})
    await repos.project.save_state(BuildState(phase="generated", built=built))
    return repos


async def add(client: AsyncClient, repos: Repos, **body: object) -> Response:
    url = f"/api/v1/projects/{repos.project_id}/deck/slides"
    return await client.post(url, json={"template_id": "table", **body})


@pytest.mark.parametrize(
    ("after_id", "order"), [("s1", ["s1", "p3", "s2"]), (None, ["s1", "s2", "p3"])]
)
async def test_add_inserts_numbers_and_records_the_slide(
    client: AsyncClient, repos: Repos, after_id: str | None, order: list[str]
) -> None:
    response = await add(client, repos, after_id=after_id, base_revision=1)
    assert response.status_code == 201
    body = response.json()
    assert (body["revision"], body["slide_id"]) == (2, "p3")
    assert [s["id"] for s in body["slides"]] == order

    deck = await repos.deck.get()
    plan = await repos.plan.load()
    state = await repos.project.load_state()
    assert deck is not None
    assert plan is not None
    assert [s.id for s in deck.slides] == order == [s.id for s in plan.slides]
    for number, slide in enumerate(deck.slides, 1):
        assert slide.elements[0].id == f"s{number}e1"
    assert (state.phase, plan.approved) == ("generated", True)
    draft = plan.slide("p3")
    assert draft is not None
    assert state.built["p3"] == BuiltSlide(content_hash=draft.content_hash, revision=2)
    assert state.built["s2"].edited


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"template_id": "nope"}, 404, "TemplateNotFoundError"),
        ({"after_id": "p9"}, 404, "SlideNotFoundError"),
        ({"base_revision": 0}, 409, "StaleDeckRevisionError"),
    ],
)
async def test_add_refuses_a_bad_request(
    client: AsyncClient, repos: Repos, body: dict[str, object], status: int, code: str
) -> None:
    response = await add(client, repos, **body)
    assert (response.status_code, response.json()["code"]) == (status, code)


async def test_add_needs_a_generated_deck(client: AsyncClient, repos: Repos) -> None:
    await repos.project.save_state(BuildState(phase="review"))
    response = await add(client, repos)
    assert (response.status_code, response.json()["code"]) == (409, "DeckNotReadyError")


async def test_add_is_refused_during_a_turn(
    client: AsyncClient, app: FastAPI, repos: Repos
) -> None:
    async with app.state.project_locks[repos.project_id]:
        response = await add(client, repos)
    assert (response.status_code, response.json()["code"]) == (409, "TurnInProgressError")


async def test_a_failed_add_changes_nothing(
    client: AsyncClient, repos: Repos, mocker: MockerFixture
) -> None:
    async def files() -> tuple[object, object, object]:
        return await repos.plan.load(), await repos.deck.get(), await repos.project.load_state()

    before = await files()
    mocker.patch.object(DeckRevisions, "commit", autospec=True, side_effect=OSError)
    with pytest.raises(OSError):
        await add(client, repos)
    assert await files() == before


async def remove(client: AsyncClient, repos: Repos, slide_id: str) -> Response:
    return await client.delete(f"/api/v1/projects/{repos.project_id}/deck/slides/{slide_id}")


async def test_remove_drops_the_slide_everywhere(client: AsyncClient, repos: Repos) -> None:
    response = await remove(client, repos, "s1")
    assert response.status_code == 200
    assert response.json()["slides"] == [{"id": "s2", "index": 0}]

    deck = await repos.deck.get()
    plan = await repos.plan.load()
    state = await repos.project.load_state()
    assert deck is not None
    assert plan is not None
    assert [s.id for s in deck.slides] == [s.id for s in plan.slides] == ["s2"]
    assert deck.slides[0].elements[0].id == "s1e1"
    assert (state.phase, plan.approved, list(state.built)) == ("generated", True, ["s2"])

    last = await remove(client, repos, "s2")
    assert (last.status_code, last.json()["code"]) == (409, "LastSlideError")
    unknown = await remove(client, repos, "s1")
    assert (unknown.status_code, unknown.json()["code"]) == (404, "SlideNotFoundError")
