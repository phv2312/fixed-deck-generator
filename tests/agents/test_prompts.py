import pytest

from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.examples import FewShotLibrary
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.upload.prompts import UploadPrompts
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.models.upload import UploadManifest
from decks.slides.models import Issue

UPLOAD = UploadManifest(
    id="u1", path="assets/u1.png", alt="a chart", name="a.png", mime="image/png", width=1, height=1
)


def make_plan() -> Plan:
    return Plan(
        theme="green",
        meta={"audience": "engineers"},
        slides=[
            PlannedSlide(id="p1", kind="cover", purpose="open", title="One"),
            PlannedSlide(
                id="p2",
                kind="figure",
                purpose="show",
                title="Two",
                content=ContentBlock(summary="the point", image="assets/u1.png", source=""),
            ),
        ],
    )


def test_interview_prompt_ends_with_the_state() -> None:
    prompt = InterviewPrompts().interview(state='{"slides": []}', uploads="UPLOADS")

    assert prompt.endswith('Current plan:\n{"slides": []}')
    assert "catalog" not in prompt
    assert "variety" not in prompt
    assert "{{" not in prompt


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        (DeckPrompts().deck(slides=[], uploads="NONE"), "You are the deck agent."),
        (DeckPrompts().writer(FewShotLibrary().load()), "You write ONE slide"),
        (DeckPrompts().critic, "You are a strict reviewer"),
    ],
)
def test_prompts_render_completely(prompt: str, expected: str) -> None:
    assert prompt.startswith(expected)
    assert "{{" not in prompt
    assert not prompt.endswith("\n")


def test_writer_prompt_carries_the_contract_and_every_example() -> None:
    system = DeckPrompts().writer(FewShotLibrary().load())

    assert "NEVER use `<text>`" in system
    assert system.count("## Example") == 6
    assert "var(--accent)" in system


def test_critic_prompt_asks_for_visible_defects_only() -> None:
    assert "Report only defects that you can see" in DeckPrompts().critic


def test_the_brief_drops_the_picture_path_and_empty_fields() -> None:
    plan = make_plan()
    brief = SlideBrief.of(plan, plan.slides[1], [UPLOAD])

    assert "the point" in brief.request
    assert "assets/u1.png" not in brief.request
    assert "rows" not in brief.request
    assert (brief.number, brief.picture, brief.pictures) == (2, "u1.png", ["u1.png"])


def test_slide_prompt_marks_first_last_and_picture() -> None:
    plan, prompts = make_plan(), DeckPrompts()
    first = prompts.slide(SlideBrief.of(plan, plan.slides[0], [UPLOAD]))
    last = prompts.slide(SlideBrief.of(plan, plan.slides[1], [UPLOAD]))

    assert "slide tint" in first
    assert "Do not use a picture" in first
    assert "slide dark" in last
    assert "assets/u1.png" in last
    assert "1. One — open" in last


def test_a_rewrite_brief_carries_the_html_and_the_request() -> None:
    plan = make_plan()
    brief = SlideBrief.of(
        plan, plan.slides[0], [], instruction="make it red", current_html="<section>x</section>"
    )
    prompt = DeckPrompts().slide(brief)

    assert "<section>x</section>" in prompt
    assert "Change request: make it red" in prompt
    assert "never use `<img>`" in prompt


def test_a_picture_that_is_gone_is_left_out_of_the_brief() -> None:
    plan = make_plan()
    brief = SlideBrief.of(plan, plan.slides[1], [])

    assert brief.picture is None


def test_retry_prompt_lists_every_issue() -> None:
    text = DeckPrompts().retry([Issue(code="root", message="bad"), Issue(code="x", message="y")])

    assert "- [root] bad" in text
    assert "- [x] y" in text


def test_prompts_keep_internal_picture_names_off_the_slide() -> None:
    assert "Never write a picture id" in UploadPrompts().listing([UPLOAD])
