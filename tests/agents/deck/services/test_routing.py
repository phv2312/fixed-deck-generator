import pytest
from agents import Agent
from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.models import SlideBrief, SlideType
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.routing import SLIDE_DIFFICULTY, Deployments, Route
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.usage import UsageMeter
from decks.models.plan import ContentBlock, ContentSeries, Plan, PlannedSlide
from decks.slides.models import Issue
from tests.agents.deck.conftest import SECTION, autospec_checker, run_config

ALL = Deployments(normal="mid", easy="small", hard="big")
ERROR = Issue(code="no-takeaway", message="add a takeaway")


@pytest.mark.parametrize(
    ("slide_type", "deployments", "escalations", "deployment", "reason"),
    [
        ("cover", ALL, 0, "small", "cover slide is easy: deployment small"),
        ("closing", ALL, 0, "small", "closing slide is easy: deployment small"),
        ("text", ALL, 0, "mid", "text slide is normal: deployment mid"),
        ("picture", ALL, 0, "mid", "picture slide is normal: deployment mid"),
        ("table", ALL, 0, "mid", "table slide is normal: deployment mid"),
        ("chart", ALL, 0, "big", "chart slide is hard: deployment big"),
        ("diagram", ALL, 0, "big", "diagram slide is hard: deployment big"),
        ("cover", ALL, 1, "mid", "cover slide is easy, raised to normal after failed tries"),
        ("cover", ALL, 2, "big", "cover slide is easy, raised to hard after failed tries"),
        ("cover", ALL, 9, "big", "raised to hard"),
        ("diagram", ALL, 2, "big", "diagram slide is hard: deployment big"),
        ("diagram", Deployments("mid"), 0, "mid", "the only writer deployment"),
        ("diagram", Deployments("mid", easy="small"), 0, "mid", "(no hard deployment is set)"),
    ],
)
def test_the_route_table(  # FR-24
    slide_type: SlideType,
    deployments: Deployments,
    escalations: int,
    deployment: str,
    reason: str,
) -> None:
    route = Route.of(slide_type, deployments, escalations=escalations)

    assert route.deployment == deployment
    assert reason in route.reason


@pytest.mark.parametrize(
    ("content", "position", "expected"),
    [
        (ContentBlock(), 0, "cover"),
        (ContentBlock(), 2, "closing"),
        (ContentBlock(series=[ContentSeries(name="a", values=[1])]), 1, "chart"),
        (ContentBlock(stages=["a", "b"]), 1, "diagram"),
        (ContentBlock(rows=[["a"]]), 1, "table"),
        (ContentBlock(points=["a"]), 1, "text"),
    ],
)
def test_the_brief_tells_the_type_of_the_slide(
    content: ContentBlock, position: int, expected: SlideType
) -> None:
    slides = [
        PlannedSlide(id=f"p{i}", purpose="x", title="x", content=content) for i in range(1, 4)
    ]
    plan = Plan(slides=slides)

    assert SlideBrief.of(plan, slides[position], []).slide_type == expected
    assert expected in SLIDE_DIFFICULTY


async def test_failed_tries_move_up_and_stay_within_the_attempts(brief: SlideBrief) -> None:
    models = {
        name: ScriptedModel([[assistant_message(SECTION)] for _ in range(2)])
        for name in ("small", "mid", "big")
    }
    checker = autospec_checker()
    checker.check.return_value = [ERROR]
    writer = SlideWriter(
        Agent[None](name="slide-writer", instructions="write"),
        DeckPrompts(),
        checker,
        None,
        run_config(models["mid"]),
        max_attempts=4,
        concurrency=1,
        deployments=ALL,
        run_configs={n: run_config(models[n]) for n in ("small", "big")},
    )

    written = await writer.write(brief, meter=UsageMeter())  # the brief is of a cover

    assert [len(models[n].calls) for n in ("small", "mid", "big")] == [1, 1, 2]
    assert written.attempts == 4
    # Another deployment gets the texts of the conversation, then it keeps its own.
    assert [item["role"] for item in models["mid"].calls[0].input] == ["user", "assistant", "user"]
    assert len(models["big"].calls[1].input) > 3
