from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.examples import FewShotLibrary
from decks.agents.element.prompts import ElementPrompts
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.upload.prompts import UploadPrompts
from decks.models.plan import Plan, PlannedSlide
from decks.slides.models import Issue


def test_every_template_renders() -> None:
    slide = PlannedSlide(id="p1", purpose="open", title="One")
    plan = Plan(theme="green", slides=[slide])
    deck, element, upload = DeckPrompts(), ElementPrompts(), UploadPrompts()

    rendered = [
        InterviewPrompts().interview(state="{}", uploads="none"),
        deck.deck(uploads="none"),
        deck.writer(FewShotLibrary().load()),
        deck.slide(SlideBrief.of(plan, slide, [])),
        deck.retry([Issue(code="c", message="m")]),
        deck.reviewer,
        deck.review("brief"),
        element.edit,
        element.request(outer_html="<div></div>", instruction="i", slide_context="s"),
        upload.describe,
        upload.listing([]),
    ]

    assert all("{{" not in text and "{%" not in text for text in rendered[3:])
