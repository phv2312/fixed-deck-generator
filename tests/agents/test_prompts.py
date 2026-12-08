import pytest

from decks.agents.catalog import SlideCatalog
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.upload.prompts import UploadPrompts
from decks.models.plan import ContentBlock
from decks.models.upload import UploadManifest


def test_interview_prompt_sends_charts_to_slide_kinds() -> None:
    prompt = InterviewPrompts().interview(catalog=SlideCatalog().prompt, state="{}", uploads="")

    assert "create_chart" not in prompt
    assert "Charts are slide kinds, never pictures" in prompt
    assert "content.categories" in prompt


def test_interview_prompt_ends_with_the_state_and_the_catalog() -> None:
    prompt = InterviewPrompts().interview(
        catalog="CATALOG {x}", state='{"slides": []}', uploads="UPLOADS"
    )

    assert 'Current plan:\n{"slides": []}\n\n' in prompt
    assert prompt.endswith("Slide kind catalog:\nCATALOG {x}")


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        (DeckPrompts().fill, "You fill the parameters of ONE slide"),
        (DeckPrompts().deck(slides=[], uploads="NONE"), "You are the deck agent."),
    ],
)
def test_prompts_render_completely(prompt: str, expected: str) -> None:
    assert prompt.startswith(expected)
    assert "{{" not in prompt
    assert not prompt.endswith("\n")


def test_plan_content_holds_the_category_labels_of_a_chart() -> None:
    block = ContentBlock(categories=["Q1", "Q2"])

    assert block.categories == ["Q1", "Q2"]


def test_prompts_keep_internal_picture_names_off_the_slide() -> None:
    upload = UploadManifest(
        id="u1",
        path="assets/u1.png",
        alt="a chart",
        name="a.png",
        mime="image/png",
        width=1,
        height=1,
    )

    assert "Never write a picture id" in UploadPrompts().listing([upload])
    assert "never write a picture id" in DeckPrompts().fill
