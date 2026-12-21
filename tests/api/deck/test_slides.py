from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pytest_mock import MockerFixture

from decks.agents.deck.models import WrittenSlide
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.element.services import ElementAiEditor
from decks.agents.exceptions import ElementEditFailedError
from decks.container import Container
from decks.models.review import Finding, Verdict
from decks.models.usage import TokenUsage
from decks.repos import Repos
from decks.slides.models import SlideHtml
from tests.api.deck.conftest import section


async def ids(repos: Repos) -> tuple[list[str], list[str]]:
    deck, plan = await repos.deck.get(), await repos.plan.get()
    return [s.id for s in deck.slides], [s.id for s in plan.slides]


@pytest.mark.parametrize(
    ("index", "order"),
    [(0, ["p3", "s1", "s2"]), (1, ["s1", "p3", "s2"]), (2, ["s1", "s2", "p3"])],
)
async def test_add_blank_puts_the_slide_at_the_index(
    client: AsyncClient, base: str, repos: Repos, index: int, order: list[str]
) -> None:
    response = await client.post(
        base + "/slides", json={"mode": "blank", "index": index, "base_revision": 1}
    )
    assert response.status_code == 200
    body = response.json()
    assert [s["id"] for s in body["slides"]] == order
    assert body["revision"] > 1
    assert await ids(repos) == (order, order)


async def test_add_duplicate_copies_the_slide_before_the_index(
    client: AsyncClient, base: str, repos: Repos
) -> None:
    response = await client.post(
        base + "/slides", json={"mode": "duplicate", "index": 2, "base_revision": 1}
    )
    assert response.status_code == 200
    slides = (await repos.deck.get()).slides
    assert slides[2].id == "p3"
    assert slides[2].html == slides[1].html


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"mode": "blank", "index": 3}, 404, "SlideIndexNotFoundError"),
        ({"mode": "duplicate", "index": 0}, 404, "SlideIndexNotFoundError"),
        ({"mode": "blank", "index": 1, "base_revision": 0}, 409, "StaleDeckRevisionError"),
        ({"mode": "ai", "index": 1}, 422, "ValidationError"),
    ],
)
async def test_add_refuses_a_bad_request(
    client: AsyncClient, base: str, body: dict[str, object], status: int, code: str
) -> None:
    response = await client.post(base + "/slides", json={"base_revision": 1, **body})
    assert (response.status_code, response.json()["code"]) == (status, code)


async def test_add_needs_a_generated_deck(client: AsyncClient, base: str, repos: Repos) -> None:
    await repos.project.set_phase("draft")
    response = await client.post(
        base + "/slides", json={"mode": "blank", "index": 0, "base_revision": 1}
    )
    assert (response.status_code, response.json()["code"]) == (409, "DeckNotReadyError")


async def test_add_ai_writes_the_slide_from_the_instruction(
    client: AsyncClient, app: FastAPI, base: str, repos: Repos, mocker: MockerFixture
) -> None:
    writer = mocker.create_autospec(SlideWriter, instance=True)
    writer.write = AsyncMock(return_value=WrittenSlide(html=SlideHtml(text=section("Written"))))
    container: Container = app.state.container
    container.__dict__["slide_writer"] = writer
    response = await client.post(
        base + "/slides",
        json={"mode": "ai", "index": 1, "instruction": "Explain sharding", "base_revision": 1},
    )
    assert response.status_code == 200
    deck = await repos.deck.get()
    assert [s.id for s in deck.slides][1] == "p3"
    assert deck.slides[1].html == section("Written")
    assert writer.write.await_args.args[0].instruction == "Explain sharding"
    plan = await repos.plan.get()
    assert plan.slides[1].purpose == "Explain sharding"


async def test_a_slide_that_ai_adds_asks_what_only_the_user_can_decide(  # FR-21
    client: AsyncClient, app: FastAPI, base: str, mocker: MockerFixture
) -> None:
    html = section("Written")
    asking = Finding(kind="ask", where="chart", problem="Which unit?", fix="")
    verdict = Verdict(passed=False, findings=[asking], hash=Verdict.hash_of(html, "green"))
    writer = mocker.create_autospec(SlideWriter, instance=True)
    writer.write = AsyncMock(return_value=WrittenSlide(html=SlideHtml(text=html), verdict=verdict))
    app.state.container.__dict__["slide_writer"] = writer

    await client.post(
        base + "/slides",
        json={"mode": "ai", "index": 1, "instruction": "Explain", "base_revision": 1},
    )

    asked = await client.get(base.removesuffix("/deck") + "/questions")
    [question] = asked.json()["questions"]
    assert (question["slide_id"], "Which unit?" in question["text"]) == ("p3", True)


async def test_add_ai_at_the_start_is_written_at_the_start(
    client: AsyncClient, app: FastAPI, base: str, repos: Repos, mocker: MockerFixture
) -> None:
    writer = mocker.create_autospec(SlideWriter, instance=True)
    writer.write = AsyncMock(return_value=WrittenSlide(html=SlideHtml(text=section("Written"))))
    container: Container = app.state.container
    container.__dict__["slide_writer"] = writer
    response = await client.post(
        base + "/slides",
        json={"mode": "ai", "index": 0, "instruction": "Intro", "base_revision": 1},
    )
    assert response.status_code == 200
    brief = writer.write.await_args.args[0]
    assert (brief.number, brief.is_first, brief.is_last) == (1, False, False)
    assert (await repos.deck.get()).slides[0].html == section("Written")


async def test_add_ai_restores_the_deck_when_the_writer_fails(
    client: AsyncClient, app: FastAPI, base: str, repos: Repos, mocker: MockerFixture
) -> None:
    writer = mocker.create_autospec(SlideWriter, instance=True)
    writer.write = AsyncMock(side_effect=RuntimeError("boom"))
    container: Container = app.state.container
    container.__dict__["slide_writer"] = writer
    with pytest.raises(RuntimeError):
        await client.post(
            base + "/slides",
            json={"mode": "ai", "index": 1, "instruction": "x", "base_revision": 1},
        )
    assert await ids(repos) == (["s1", "s2"], ["s1", "s2"])


async def test_delete_removes_the_slide_from_the_deck_and_the_plan(
    client: AsyncClient, base: str, repos: Repos
) -> None:
    response = await client.delete(base + "/slides/0", params={"base_revision": 1})
    assert response.status_code == 200
    assert [s["id"] for s in response.json()["slides"]] == ["s2"]
    assert await ids(repos) == (["s2"], ["s2"])


async def test_delete_refuses_the_last_slide(client: AsyncClient, base: str) -> None:
    first = await client.delete(base + "/slides/0", params={"base_revision": 1})
    revision = first.json()["revision"]
    last = await client.delete(base + "/slides/0", params={"base_revision": revision})
    assert (last.status_code, last.json()["code"]) == (409, "LastSlideError")


async def test_delete_with_a_stale_revision_is_409(client: AsyncClient, base: str) -> None:
    response = await client.delete(base + "/slides/0", params={"base_revision": 0})
    assert (response.status_code, response.json()["code"]) == (409, "StaleDeckRevisionError")


@pytest.mark.parametrize(
    ("index", "to", "order"), [(0, 1, ["s2", "s1"]), (1, 0, ["s2", "s1"]), (0, 0, ["s1", "s2"])]
)
async def test_move_puts_the_slide_at_the_position(
    client: AsyncClient, base: str, repos: Repos, index: int, to: int, order: list[str]
) -> None:
    response = await client.post(
        base + f"/slides/{index}/move", json={"to": to, "base_revision": 1}
    )
    assert response.status_code == 200
    assert [s["id"] for s in response.json()["slides"]] == order
    assert await ids(repos) == (order, order)


async def test_move_refuses_a_position_past_the_end(client: AsyncClient, base: str) -> None:
    response = await client.post(base + "/slides/0/move", json={"to": 2, "base_revision": 1})
    assert (response.status_code, response.json()["code"]) == (404, "SlideIndexNotFoundError")


def install_editor(app: FastAPI, mocker: MockerFixture) -> AsyncMock:
    editor = mocker.create_autospec(ElementAiEditor, instance=True)
    editor.edit = AsyncMock(return_value='<div class="t">New</div>')
    container: Container = app.state.container
    container.__dict__["element_ai"] = editor
    return editor.edit


async def test_ai_edit_returns_the_new_element_and_saves_nothing(
    client: AsyncClient, app: FastAPI, base: str, repos: Repos, mocker: MockerFixture
) -> None:
    edit = install_editor(app, mocker)
    response = await client.post(
        base + "/slides/0/ai-edit",
        json={"outer_html": '<div class="t">Old</div>', "instruction": "Change it"},
    )
    assert response.status_code == 200
    assert response.json() == {"outer_html": '<div class="t">New</div>'}
    assert edit.await_args.args[:2] == ('<div class="t">Old</div>', "Change it")
    assert (await repos.deck.get()).revision == 1


async def test_ai_edit_failure_is_422_and_the_tokens_are_recorded(
    client: AsyncClient, app: FastAPI, base: str, mocker: MockerFixture
) -> None:
    edit = install_editor(app, mocker)
    edit.side_effect = ElementEditFailedError("no valid element")
    response = await client.post(
        base + "/slides/0/ai-edit", json={"outer_html": "<div>a</div>", "instruction": "x"}
    )
    assert (response.status_code, response.json()["code"]) == (422, "ElementEditFailedError")


async def test_ai_edit_is_refused_when_the_token_budget_is_used(
    client: AsyncClient, app: FastAPI, base: str, repos: Repos, mocker: MockerFixture
) -> None:
    edit = install_editor(app, mocker)
    await repos.usage.set_budget(1)
    await repos.usage.add(TokenUsage(input=5, requests=1))
    response = await client.post(
        base + "/slides/0/ai-edit", json={"outer_html": "<div>a</div>", "instruction": "x"}
    )
    assert (response.status_code, response.json()["code"]) == (409, "TokenBudgetExceededError")
    edit.assert_not_awaited()
