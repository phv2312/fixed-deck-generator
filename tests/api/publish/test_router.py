import inspect
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient, Response

from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.api.publish import router as publish
from decks.jobs.models import HoldCode, Run
from decks.models.holds import HOLD_RULES
from decks.models.review import Publication, Verdict
from decks.models.slides import Deck, Slide
from decks.repos import Repos, ReviewRepository
from decks.slides.exceptions import ChromeFailedError
from decks.slides.models import Issue


def passing(html: str, theme: str) -> Verdict:
    return Verdict(passed=True, findings=[], hash=Verdict.hash_of(html, "green"))


@pytest.fixture
def checker(app: FastAPI) -> SlideChecker:
    checker = create_autospec(SlideChecker, instance=True)
    checker.check_all = AsyncMock(side_effect=lambda slides, theme: [[] for _ in slides])
    app.state.container.__dict__["checker"] = checker
    return checker


@pytest.fixture
def reviewer(app: FastAPI) -> SlideReviewer:
    reviewer = create_autospec(SlideReviewer, instance=True)
    reviewer.review = AsyncMock(
        side_effect=lambda slide, theme, brief, **_: passing(slide.text, theme)
    )
    app.state.container.__dict__["reviewer"] = reviewer
    return reviewer


@pytest.fixture
async def project(app: FastAPI, client: AsyncClient, deck: Deck, checker: SlideChecker) -> Repos:
    """A deck as an older version of the app left it: no verdict."""
    created = (await client.post("/api/v1/projects", json={"name": "Demo"})).json()
    repos = await app.state.container.repositories.for_project(created["id"])
    await repos.deck.save(deck)
    return repos


def url(repos: Repos, path: str) -> str:
    return f"/api/v1/projects/{repos.project_id}{path}"


async def holds(client: AsyncClient, repos: Repos) -> list[dict[str, Any]]:
    return (await client.get(url(repos, "/holds"))).json()["holds"]


async def publish_revision(client: AsyncClient, repos: Repos, revision: int = 1) -> Response:
    return await client.post(url(repos, "/publish"), json={"revision": revision})


def test_every_hold_code_has_a_rule() -> None:  # FR-9, FR-23
    assert set(HOLD_RULES) == set(HoldCode)
    assert all(rule.reason and rule.way_forward for rule in HOLD_RULES.values())


async def test_a_deck_without_verdicts_is_published_after_an_override(
    client: AsyncClient, project: Repos
) -> None:
    refused = await publish_revision(client, project)
    found = await holds(client, project)
    for hold in found:
        await client.post(url(project, f"/holds/{hold['id']}/override"))
    published = await publish_revision(client, project)

    assert (refused.status_code, refused.json()["code"]) == (409, "PublishHeldError")
    assert HOLD_RULES[HoldCode.NO_VERDICT].way_forward in refused.json()["message"]
    assert [(h["slide_id"], h["code"], h["kind"]) for h in found] == [
        ("s1", "no_verdict", "soft"),
        ("s2", "no_verdict", "soft"),
    ]
    assert published.json()["revision"] == 1
    page = await client.get(url(project, "/publication/html?download=true"))
    assert "Slide 2" in page.text
    assert page.headers["content-disposition"].startswith("attachment")


async def test_a_failing_reviewer_keeps_the_deck_unpublished(  # FR-19
    client: AsyncClient, project: Repos, reviewer: SlideReviewer
) -> None:
    reviewer.review.side_effect = None
    reviewer.review.return_value = None

    after = await client.post(url(project, "/review"))

    assert [h["code"] for h in after.json()["holds"]] == ["no_verdict", "no_verdict"]
    assert (await publish_revision(client, project)).status_code == 409


async def test_a_changed_character_needs_a_new_verdict(  # FR-20
    client: AsyncClient, project: Repos, reviewer: SlideReviewer, deck: Deck
) -> None:
    assert (await client.post(url(project, "/review"))).json()["holds"] == []
    first = deck.slides[0]
    changed = Slide(id=first.id, html=first.html.replace("Slide 1", "Slide I"))
    await project.deck.commit(deck.with_slide(0, changed))

    [stale] = await holds(client, project)
    reviewer.review.reset_mock()
    reviewed = await client.post(url(project, "/review"))

    assert (stale["slide_id"], stale["code"]) == ("s1", "no_verdict")
    assert reviewed.json() == {"revision": 2, "holds": []}
    reviewer.review.assert_awaited_once()  # the unchanged slide keeps its verdict
    assert (await publish_revision(client, project, 2)).status_code == 200


async def test_an_override_does_not_outlive_the_version_of_the_slide(
    client: AsyncClient, project: Repos, deck: Deck
) -> None:
    [hold, _] = await holds(client, project)
    await client.post(url(project, f"/holds/{hold['id']}/override"))
    await project.deck.commit(deck.with_slide(0, Slide(id="s1", html=deck.slides[1].html)))

    gone = await client.post(url(project, f"/holds/{hold['id']}/override"))

    assert gone.status_code == 404
    assert not any(h["overridden"] for h in await holds(client, project))


async def test_error_slides_hold_the_publish(  # FR-23
    client: AsyncClient,
    project: Repos,
    reviewer: SlideReviewer,
    checker: SlideChecker,
    deck: Deck,
) -> None:
    plain = Slide(id="s2", html=SlidePlaceholder.html("A title", "It's plain"))
    await project.deck.save(deck.with_slide(1, plain))
    await client.post(url(project, "/review"))
    checker.check_all.side_effect = lambda slides, theme: [
        [Issue(code="overflow", message="too wide")],
        [],
    ]

    found = await holds(client, project)
    checker.check_all.side_effect = ChromeFailedError("boom")
    unchecked = await holds(client, project)

    assert [(h["slide_id"], h["code"]) for h in found] == [("s1", "layout"), ("s2", "placeholder")]
    assert [h["code"] for h in unchecked] == ["unchecked", "placeholder"]
    reviewer.review.assert_awaited_once()  # a stand-in slide is not worth a review


async def test_running_writers_are_a_fixed_hold(
    app: FastAPI, client: AsyncClient, project: Repos
) -> None:
    await app.state.container.job_stores.runs.save(Run(id="r", project_id=project.project_id))

    hold = (await holds(client, project))[0]
    refused = await client.post(url(project, f"/holds/{hold['id']}/override"))

    assert (hold["code"], hold["kind"], hold["slide_id"]) == ("writing", "fixed", None)
    assert (refused.status_code, refused.json()["code"]) == (409, "HoldFixedError")


async def test_a_deck_that_changed_after_the_approval_is_refused(  # FR-23
    client: AsyncClient, project: Repos, reviewer: SlideReviewer, deck: Deck
) -> None:
    await client.post(url(project, "/review"))
    await project.deck.commit(deck)

    refused = await publish_revision(client, project, 1)

    assert (refused.status_code, refused.json()["code"]) == (409, "StaleDeckRevisionError")
    assert (await client.get(url(project, "/publication"))).json() is None


@pytest.mark.parametrize("written", [True, False])
async def test_an_unclear_write_is_read_back_and_never_sent_again(  # FR-23
    client: AsyncClient,
    project: Repos,
    reviewer: SlideReviewer,
    monkeypatch: pytest.MonkeyPatch,
    *,
    written: bool,
) -> None:
    await client.post(url(project, "/review"))
    real, sent = ReviewRepository.publish, []

    async def lost(self: ReviewRepository, publication: Publication) -> None:
        sent.append(publication)
        if written:
            await real(self, publication)
        raise OSError

    monkeypatch.setattr(ReviewRepository, "publish", lost)

    if written:
        first = await publish_revision(client, project)
        again = await publish_revision(client, project)
        assert (first.status_code, again.json()) == (200, first.json())
    else:
        with pytest.raises(OSError):
            await publish_revision(client, project)
        assert await project.review.publication() is None
    assert len(sent) == 1


def test_every_route_is_documented() -> None:
    for route in publish.router.routes:
        assert isinstance(route, APIRoute)
        assert route.summary
        assert route.description
        assert route.responses
        assert inspect.iscoroutinefunction(route.endpoint)
