import asyncio
from unittest.mock import AsyncMock, create_autospec

from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.services.reviewer import SlideReviewer
from decks.jobs.repos import JobStores
from decks.jobs.services import DeckJobs
from decks.models.review import Finding, Verdict
from decks.repos import ProjectRepositories, Repos
from decks.slides.models import SlideHtml
from tests.agents.deck.conftest import SECTION, autospec_checker, make_writer
from tests.jobs.conftest import finished, make_jobs, spawn


async def test_a_run_keeps_the_verdicts_and_asks_the_user(  # FR-19, FR-21
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    release = asyncio.Event()
    asking = Finding(kind="ask", where="title", problem="Which year?", fix="")

    async def judge(slide: SlideHtml, theme: str, brief: str, **_: object) -> Verdict:
        await release.wait()
        findings = [asking] if "Slide 1" in brief else []
        return Verdict(
            passed=not findings, findings=findings, hash=Verdict.hash_of(slide.text, "green")
        )

    reviewer = create_autospec(SlideReviewer, instance=True)
    reviewer.review = AsyncMock(side_effect=judge)
    checker = autospec_checker()
    checker.check.return_value = []
    model = ScriptedModel([[assistant_message(SECTION)]] * 3)
    jobs = make_jobs(stores, repositories, make_writer(model, checker, reviewer))

    await spawn(jobs)
    async with asyncio.timeout(5):
        while "reviewing" not in (await _statuses(jobs)):
            await asyncio.sleep(0.01)
    release.set()
    run = await finished(jobs)

    [question] = await jobs.questions("demo")
    assert (question.slide_id, "Which year?" in question.text) == ("p1", True)
    assert [t.status for t in run.slides] == ["done"] * 3
    verdict = (await project.review.log()).verdicts[Verdict.hash_of(SECTION, "green")]
    assert verdict.hash == Verdict.hash_of((await project.deck.get()).slides[0].html, "green")


async def _statuses(jobs: DeckJobs) -> list[str]:
    run = await jobs.latest("demo")
    return [t.status for t in run.slides] if run else []
