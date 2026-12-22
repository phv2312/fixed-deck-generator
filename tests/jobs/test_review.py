import asyncio
from unittest.mock import AsyncMock, create_autospec

import pytest
from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.models import Finding, Review
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.jobs.repos import JobStores
from decks.jobs.services import DeckJobs
from decks.repos import ProjectRepositories
from decks.slides.models import SlideHtml
from tests.agents.deck.conftest import SECTION, autospec_checker, make_writer
from tests.jobs.conftest import finished, make_jobs, spawn
from tests.polling import until


@pytest.mark.usefixtures("project")
async def test_a_run_asks_the_user_what_the_reviewer_cannot_decide(  # FR-19, FR-21
    stores: JobStores, repositories: ProjectRepositories
) -> None:
    release = asyncio.Event()
    asking = Finding(kind="ask", where="title", problem="Which year?", fix="")

    async def judge(slide: SlideHtml, theme: str, brief: str, **_: object) -> Review:
        await release.wait()
        findings = [asking] if "Slide 1" in brief else []
        return Review(passed=not findings, findings=findings)

    reviewer = create_autospec(SlideReviewer, instance=True)
    reviewer.review = AsyncMock(side_effect=judge)
    checker = autospec_checker()
    checker.check.return_value = []
    model = ScriptedModel([[assistant_message(SECTION)]] * 3)
    jobs = make_jobs(stores, repositories, make_writer(model, checker, reviewer))

    await spawn(jobs)

    async def reviewing() -> bool:
        return "reviewing" in await _statuses(jobs)

    await until(reviewing)
    release.set()
    run = await finished(jobs)

    [question] = await jobs.questions("demo")
    assert (question.slide_id, "Which year?" in question.text) == ("p1", True)
    assert [t.status for t in run.slides] == ["done"] * 3


async def _statuses(jobs: DeckJobs) -> list[str]:
    run = await jobs.latest("demo")
    return [t.status for t in run.slides] if run else []
