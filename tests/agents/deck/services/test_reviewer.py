import json
from unittest.mock import AsyncMock, create_autospec

from agents import Agent
from agents.testing import ScriptedModel, assistant_message
from openai import APIConnectionError

from decks.agents.deck.factories import build_slide_reviewer_agent
from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.reviewer import ReviewSession, SlideReviewer
from decks.agents.usage import UsageMeter
from decks.models.review import Review, Verdict
from decks.slides.models import Issue, SlideHtml
from decks.slides.render import SlideRenderer
from tests.agents.deck.conftest import SECTION, autospec_checker, make_writer, run_config

PNG = b"\x89PNG-fake"
CHANGED = SECTION.replace(">K<", ">Longer takeaway<")


def review(*kinds: str) -> str:
    findings = [{"kind": k, "where": "title", "problem": f"{k} it", "fix": "do"} for k in kinds]
    return json.dumps({"passed": set(kinds) <= {"note"}, "findings": findings})


def make_reviewer(model: ScriptedModel, renderer: SlideRenderer | None = None) -> SlideReviewer:
    agent = Agent[None](name="slide-reviewer", instructions="review", output_type=Review)
    return SlideReviewer(agent, renderer or make_renderer(), DeckPrompts(), run_config(model))


def make_renderer() -> SlideRenderer:
    renderer = create_autospec(SlideRenderer, instance=True)
    renderer.png = AsyncMock(return_value=PNG)
    return renderer


async def judge(reply: str) -> Verdict | None:
    model = ScriptedModel([[assistant_message(reply)]])
    return await make_reviewer(model).review(
        SlideHtml(text=SECTION), "green", "brief", meter=UsageMeter()
    )


def test_the_reviewer_has_no_tool_that_writes() -> None:  # FR-19
    agent = build_slide_reviewer_agent()

    assert (agent.tools, agent.handoffs, agent.mcp_servers) == ([], [], [])


async def test_the_brief_the_html_and_the_picture_go_to_the_model() -> None:
    model = ScriptedModel([[assistant_message(review("fix"))]])
    renderer, meter = make_renderer(), UsageMeter()

    verdict = await make_reviewer(model, renderer).review(
        SlideHtml(text=SECTION), "green", "the brief", meter=meter, images={"u1.png": "data:x"}
    )

    assert verdict is not None
    assert (verdict.passed, verdict.hash) == (False, Verdict.hash_of(SECTION, "green"))
    text, image = model.calls[0].input[0]["content"]
    assert "the brief" in text["text"]
    assert SECTION in text["text"]
    assert image["image_url"].startswith("data:image/png;base64,")
    assert meter.total.requests == 1
    renderer.png.assert_awaited_once_with(
        SlideHtml(text=SECTION), "green", images={"u1.png": "data:x"}
    )


async def test_a_pass_with_a_blocking_finding_is_refused() -> None:  # FR-20
    reply = json.loads(review("ask"))

    assert await judge(json.dumps({**reply, "passed": True})) is None


async def test_an_unreadable_or_failed_review_gives_no_verdict() -> None:  # FR-19
    model = ScriptedModel([APIConnectionError(request=None)])  # ty: ignore[invalid-argument-type]

    assert await judge("looks fine") is None
    assert (
        await make_reviewer(model).review(SlideHtml(text=SECTION), "green", "b", meter=UsageMeter())
        is None
    )


def test_one_changed_character_or_theme_makes_another_version() -> None:  # FR-20
    hashes = {
        Verdict.hash_of(SECTION, "green"),
        Verdict.hash_of(SECTION.replace(">T<", ">t<"), "green"),
        Verdict.hash_of(SECTION, "orange"),
    }

    assert len(hashes) == 3


async def test_the_second_round_sends_only_the_changes_and_open_findings() -> None:  # FR-22
    model = ScriptedModel(
        [
            [assistant_message(review("fix", "note"))],
            [assistant_message(review())],
            [assistant_message(review())],
        ]
    )
    reviewer, session = make_reviewer(model), ReviewSession()
    for html in (SECTION, CHANGED):
        await reviewer.review(
            SlideHtml(text=html), "green", "the brief", meter=UsageMeter(), session=session
        )

    second = model.calls[1].input[-1]["content"][0]["text"]
    assert "Longer takeaway" in second
    assert "fix it" in second
    assert "note it" not in second
    assert "the brief" not in second
    assert '<div class="t">T</div>' not in second  # unchanged

    await reviewer.review(SlideHtml(text=CHANGED), "green", "the brief", meter=UsageMeter())
    [fresh] = model.calls[2].input
    assert "the brief" in fresh["content"][0]["text"]
    assert CHANGED in fresh["content"][0]["text"]


async def test_each_kind_of_finding_goes_its_own_way(brief: SlideBrief) -> None:  # FR-21
    writer_model = ScriptedModel([[assistant_message(SECTION)], [assistant_message(CHANGED)]])
    reviewer_model = ScriptedModel(
        [[assistant_message(review("fix", "ask", "note"))], [assistant_message(review("ask"))]]
    )
    checker = autospec_checker()
    checker.check.return_value = []

    written = await make_writer(writer_model, checker, make_reviewer(reviewer_model)).write(
        brief, meter=UsageMeter()
    )

    retry = str(writer_model.calls[1].input[-1])
    assert "fix it" in retry
    assert "ask it" not in retry
    assert "note it" not in retry
    assert (written.attempts, written.errors) == (2, [])  # an `ask` is not written again
    assert written.verdict is not None
    assert written.verdict.hash == Verdict.hash_of(CHANGED, brief.theme)


async def test_fix_rounds_stay_inside_the_tries_of_the_writer(brief: SlideBrief) -> None:  # FR-21
    writer_model = ScriptedModel([[assistant_message(SECTION)]] * 2)
    reviewer_model = ScriptedModel([[assistant_message(review("fix"))]] * 2)
    checker = autospec_checker()
    checker.check.return_value = []

    writer = make_writer(writer_model, checker, make_reviewer(reviewer_model), max_attempts=2)
    written = await writer.write(brief, meter=UsageMeter())

    assert [i.code for i in written.errors] == ["visual"]
    writer_model.assert_complete()


async def test_the_reviewer_runs_only_after_the_checks_pass(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.return_value = [Issue(code="overflow", message="m")]
    reviewer = create_autospec(SlideReviewer, instance=True)

    await make_writer(model, checker, reviewer, max_attempts=1).write(brief, meter=UsageMeter())

    reviewer.review.assert_not_awaited()


async def test_the_reviewer_hears_what_the_user_said(brief: SlideBrief) -> None:  # FR-12
    said = brief.model_copy(update={"messages": ["Leave the chart out"]})
    checker = autospec_checker()
    checker.check.return_value = []
    reviewer_model = ScriptedModel([[assistant_message(review())]])
    writer_model = ScriptedModel([[assistant_message(SECTION)]])

    await make_writer(writer_model, checker, make_reviewer(reviewer_model)).write(
        said, meter=UsageMeter()
    )

    assert "Leave the chart out" in str(reviewer_model.calls[0].input)
