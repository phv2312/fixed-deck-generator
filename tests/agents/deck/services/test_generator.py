import asyncio
from unittest.mock import AsyncMock

import pytest

from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.services.deck_checks import DeckChecks
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import PlanNotApprovedError
from decks.agents.usage import UsageMeter
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError
from decks.slides.models import Issue, SlideHtml
from tests.agents.conftest import make_context, make_writer
from tests.agents.deck.conftest import SECTION


def written(text: str = SECTION, issues: list[Issue] | None = None) -> WrittenSlide:
    return WrittenSlide(html=SlideHtml(text=text), issues=issues or [])


def generator(repos: Repos, writer: SlideWriter) -> DeckGenerator:
    return DeckGenerator.from_context(make_context(repos), writer)


async def built_deck(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    slides = [Slide(id=s.id, html=f"{SECTION}old") for s in plan.slides]
    await repos.deck.save(Deck(revision=1, theme="green", slides=slides))


async def test_rewrite_changes_one_slide_and_sends_the_old_html(repos: Repos, plan: Plan) -> None:
    await built_deck(repos, plan)
    writer = make_writer()
    writer.write = AsyncMock(return_value=written(f"{SECTION}new"))

    done = await generator(repos, writer).rewrite(plan, "p2", "make it red")

    deck = await repos.deck.get()
    assert [s.html for s in deck.slides] == [f"{SECTION}old", f"{SECTION}new"]
    assert (deck.revision, done.errors) == (2, [])
    brief = writer.write.await_args.args[0]
    assert (brief.instruction, brief.current_html) == ("make it red", f"{SECTION}old")


async def test_rewrite_of_an_unknown_slide(repos: Repos, plan: Plan) -> None:
    await built_deck(repos, plan)

    with pytest.raises(SlideNotFoundError):
        await generator(repos, make_writer()).rewrite(plan, "p9", "x")


async def test_rewrite_refuses_a_plan_that_is_not_approved(repos: Repos, plan: Plan) -> None:
    with pytest.raises(PlanNotApprovedError):
        await generator(repos, make_writer()).rewrite(
            plan.model_copy(update={"approved": False}), "p1", "x"
        )


async def test_set_theme_recolors_the_deck_and_checks_every_slide(repos: Repos, plan: Plan) -> None:
    await built_deck(repos, plan)
    writer = make_writer()
    writer.checker.check_all = AsyncMock(return_value=[[], [Issue(code="contrast", message="x")]])

    report = await DeckChecks(repos, writer.checker).set_theme("orange")

    deck, saved = await repos.deck.get(), await repos.plan.get()
    assert (deck.theme, saved.theme, saved.approved) == ("orange", "orange", True)
    sections, theme = writer.checker.check_all.await_args.args
    assert (len(sections), theme) == (2, "orange")
    assert [(i.slide_id, i.code) for i in report.issues] == [("p2", "contrast")]


def test_a_plain_slide_stands_in_for_one_that_cannot_be_written() -> None:
    draft = PlannedSlide(
        id="p1", purpose="explain", title="Slide 1", content=ContentBlock(summary="A fact.")
    )

    made = DeckGenerator.stand_in(draft)

    assert 'class="t">Slide 1<' in made.html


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
        await asyncio.sleep(0)  # the other writers get a turn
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
