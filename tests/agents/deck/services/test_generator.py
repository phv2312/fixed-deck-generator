import asyncio
from unittest.mock import AsyncMock

import pytest

from decks.agents.context import ProjectContext
from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import PlanNotApprovedError, SlideNotWrittenError
from decks.agents.usage import UsageMeter
from decks.models.plan import Plan
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError, TokenBudgetExceededError
from decks.slides.models import Issue, SlideHtml
from tests.agents.conftest import make_context, make_writer
from tests.agents.deck.conftest import SECTION
from tests.conftest import phase_of


def written(text: str = SECTION, issues: list[Issue] | None = None) -> WrittenSlide:
    return WrittenSlide(html=SlideHtml(text=text), issues=issues or [])


def generator(repos: Repos, writer: SlideWriter) -> tuple[DeckGenerator, ProjectContext]:
    ctx = make_context(repos, writer=writer)
    return DeckGenerator.from_context(ctx), ctx


async def test_every_plan_slide_becomes_a_slide_and_the_phase_follows(
    repos: Repos, plan: Plan
) -> None:
    writer = make_writer()
    writer.write = AsyncMock(side_effect=[written(f"{SECTION}1"), written(f"{SECTION}2")])
    gen, ctx = generator(repos, writer)

    report = await gen.generate(plan)

    deck = await repos.deck.get()
    assert [(s.id, s.html) for s in deck.slides] == [("p1", f"{SECTION}1"), ("p2", f"{SECTION}2")]
    assert (deck.theme, deck.revision) == ("green", 1)
    assert (report.built, report.failed, report.revision) == (2, [], 1)
    assert await phase_of(repos) == "generated"
    await ctx.sink.close()
    types = [e.type async for e in ctx.sink.events()]
    assert types == ["deck_progress", "deck_progress", "deck_ready", "done"]


async def test_the_writer_gets_the_brief_the_meter_and_the_budget_check(
    repos: Repos, plan: Plan
) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, ctx = generator(repos, writer)

    await gen.generate(plan)

    brief = writer.write.await_args_list[0].args[0]
    assert isinstance(brief, SlideBrief)
    assert brief.slide_id == "p1"
    kwargs = writer.write.await_args_list[0].kwargs
    assert kwargs["meter"] is ctx.meter
    assert kwargs["budget_check"] == ctx.ensure_budget


async def test_a_slide_that_cannot_be_written_gets_a_plain_stand_in(
    repos: Repos, plan: Plan
) -> None:
    writer = make_writer()
    writer.write = AsyncMock(side_effect=[SlideNotWrittenError("p1", "no reply"), written()])
    gen, _ = generator(repos, writer)

    report = await gen.generate(plan)

    deck = await repos.deck.get()
    assert 'class="t">Slide 1<' in deck.slides[0].html
    assert (report.built, report.failed) == (1, ["p1"])
    assert "stands in" in report.warnings[0]


async def test_remaining_errors_are_in_the_report(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    issue = Issue(code="visual", message="arrow missing")
    writer.write = AsyncMock(return_value=written(issues=[issue]))
    gen, _ = generator(repos, writer)

    report = await gen.generate(plan)

    assert {(i.slide_id, i.code) for i in report.issues} == {("p1", "visual"), ("p2", "visual")}
    assert len(report.warnings) == 2


async def test_an_unapproved_plan_is_refused(repos: Repos, plan: Plan) -> None:
    gen, _ = generator(repos, make_writer())

    with pytest.raises(PlanNotApprovedError):
        await gen.generate(plan.model_copy(update={"approved": False}))


async def test_a_failure_restores_the_phase(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(side_effect=TokenBudgetExceededError("demo", 10, 10))
    gen, _ = generator(repos, writer)

    with pytest.raises(TokenBudgetExceededError):
        await gen.generate(plan)

    assert await repos.project.phase() == "draft"
    assert await repos.deck.find() is None


async def test_a_failure_stops_the_other_slides(repos: Repos, plan: Plan) -> None:
    started, cancelled = asyncio.Event(), asyncio.Event()

    async def write(brief: SlideBrief, **_: object) -> WrittenSlide:
        if brief.number == 1:
            await started.wait()
            raise TokenBudgetExceededError("demo", 10, 10)
        started.set()
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.set()
            raise
        return written()

    writer = make_writer()
    writer.write = AsyncMock(side_effect=write)
    gen, _ = generator(repos, writer)

    with pytest.raises(TokenBudgetExceededError):
        await gen.generate(plan)

    assert cancelled.is_set()


async def test_generating_again_keeps_counting_the_revision(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)

    await gen.generate(plan)
    report = await gen.generate(plan)

    assert report.revision == 2


async def test_rewrite_changes_one_slide_and_sends_the_old_html(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written(f"{SECTION}old"))
    gen, _ = generator(repos, writer)
    await gen.generate(plan)
    writer.write = AsyncMock(return_value=written(f"{SECTION}new"))

    report = await gen.rewrite(plan, "p2", "make it red")

    deck = await repos.deck.get()
    assert [s.html for s in deck.slides] == [f"{SECTION}old", f"{SECTION}new"]
    assert (deck.revision, report.ok) == (2, True)
    brief = writer.write.await_args.args[0]
    assert (brief.instruction, brief.current_html) == ("make it red", f"{SECTION}old")


async def test_rewrite_of_an_unknown_slide(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)
    await gen.generate(plan)

    with pytest.raises(SlideNotFoundError):
        await gen.rewrite(plan, "p9", "x")


async def test_the_gate_of_the_writer_limits_the_slides_made_at_once() -> None:
    from agents.testing import ScriptedModel, assistant_message

    from tests.agents.deck.conftest import autospec_checker
    from tests.agents.deck.conftest import make_writer as real_writer

    checker = autospec_checker()
    running, peak = 0, 0

    async def check(*_: object) -> list[Issue]:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        return []

    checker.check = AsyncMock(side_effect=check)
    model = ScriptedModel([[assistant_message(SECTION)] for _ in range(4)])
    writer = real_writer(model, checker, concurrency=2)
    briefs = [
        SlideBrief(
            slide_id=f"p{i}",
            number=i,
            total=4,
            audience="a",
            theme="green",
            outline=[],
            request="{}",
            picture=None,
            picture_alt="",
            pictures=[],
            is_first=False,
            is_last=False,
        )
        for i in range(4)
    ]

    await asyncio.gather(*(writer.write(b, meter=UsageMeter()) for b in briefs))

    assert peak == 2
