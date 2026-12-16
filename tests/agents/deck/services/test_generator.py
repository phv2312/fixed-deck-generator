import asyncio
from unittest.mock import AsyncMock

import pytest

from decks.agents.context import ProjectContext
from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import PlanNotApprovedError, SlideNotWrittenError
from decks.agents.models import SlideReady
from decks.agents.usage import UsageMeter
from decks.models.plan import ContentBlock, Plan, PlannedSlideInput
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
    assert types == ["slide_ready", "slide_ready", "deck_ready", "done"]


async def test_each_slide_is_sent_as_it_is_written(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(
        side_effect=[SlideNotWrittenError("p1", "no reply"), written(f"{SECTION}2")]
    )
    gen, ctx = generator(repos, writer)

    await gen.generate(plan)

    await ctx.sink.close()
    ready = [e async for e in ctx.sink.events() if isinstance(e, SlideReady)]
    assert [(e.index, e.total, e.slide_id, e.stood_in) for e in ready] == [
        (1, 2, "p1", True),
        (2, 2, "p2", False),
    ]
    assert ready[1].html == f"{SECTION}2"
    assert 'class="t">Slide 1<' in ready[0].html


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


def new_slides(count: int = 2) -> list[PlannedSlideInput]:
    return [
        PlannedSlideInput(
            purpose="close", title=f"New {i}", content=ContentBlock(summary="A new fact.")
        )
        for i in range(1, count + 1)
    ]


async def built_deck(repos: Repos, plan: Plan, gen: DeckGenerator) -> None:
    await repos.plan.save(plan)
    await gen.generate(plan)


async def test_add_slides_writes_only_the_new_slides_at_the_end(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written(f"{SECTION}old"))
    gen, ctx = generator(repos, writer)
    await built_deck(repos, plan, gen)
    writer.write = AsyncMock(side_effect=[written(f"{SECTION}a"), written(f"{SECTION}b")])

    report = await gen.add_slides(new_slides(), None)

    deck, saved = await repos.deck.get(), await repos.plan.get()
    assert [(s.id, s.html) for s in deck.slides][2:] == [
        ("p3", f"{SECTION}a"),
        ("p4", f"{SECTION}b"),
    ]
    assert [s.html for s in deck.slides][:2] == [f"{SECTION}old"] * 2
    assert [s.id for s in saved.slides] == ["p1", "p2", "p3", "p4"]
    assert [s.added for s in saved.slides] == [False, False, True, True]
    assert saved.approved
    assert (report.built, report.failed, report.revision) == (2, [], 2)
    assert writer.write.await_count == 2
    await ctx.sink.close()
    types = [e.type async for e in ctx.sink.events()]
    assert types[-5:] == [
        "slide_ready",
        "slide_ready",
        "plan_updated",
        "deck_ready",
        "done",
    ]


async def test_the_brief_of_a_new_slide_knows_its_place_and_is_not_the_last(
    repos: Repos, plan: Plan
) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)
    await built_deck(repos, plan, gen)
    writer.write = AsyncMock(return_value=written())

    await gen.add_slides(new_slides(1), None)

    brief = writer.write.await_args.args[0]
    assert (brief.slide_id, brief.number, brief.total, brief.is_last) == ("p3", 3, 3, False)


async def test_add_slides_after_a_slide_inserts_in_the_middle(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)
    await built_deck(repos, plan, gen)

    await gen.add_slides(new_slides(1), "p1")

    assert [s.id for s in (await repos.deck.get()).slides] == ["p1", "p3", "p2"]
    assert [s.id for s in (await repos.plan.get()).slides] == ["p1", "p3", "p2"]


async def test_add_slides_after_an_unknown_slide_changes_nothing(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)
    await built_deck(repos, plan, gen)
    before = await repos.plan.get()

    with pytest.raises(SlideNotFoundError):
        await gen.add_slides(new_slides(), "p9")

    assert await repos.plan.get() == before
    assert len((await repos.deck.get()).slides) == 2


async def test_a_new_slide_that_cannot_be_written_gets_a_stand_in(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)
    await built_deck(repos, plan, gen)
    writer.write = AsyncMock(side_effect=[SlideNotWrittenError("p3", "no reply"), written()])

    report = await gen.add_slides(new_slides(), None)

    assert (report.built, report.failed) == (1, ["p3"])
    assert len((await repos.deck.get()).slides) == 4


async def test_a_failure_while_adding_restores_the_plan(repos: Repos, plan: Plan) -> None:
    writer = make_writer()
    writer.write = AsyncMock(return_value=written())
    gen, _ = generator(repos, writer)
    await built_deck(repos, plan, gen)
    before = await repos.plan.get()
    writer.write = AsyncMock(side_effect=TokenBudgetExceededError("demo", 10, 10))

    with pytest.raises(TokenBudgetExceededError):
        await gen.add_slides(new_slides(), None)

    assert await repos.plan.get() == before
    assert len((await repos.deck.get()).slides) == 2


async def test_add_slides_refuses_a_plan_that_is_not_approved(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan.model_copy(update={"approved": False}))
    gen, _ = generator(repos, make_writer())

    with pytest.raises(PlanNotApprovedError):
        await gen.add_slides(new_slides(), None)
