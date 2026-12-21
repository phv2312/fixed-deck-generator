from collections.abc import Sequence
from pathlib import Path

from decks.agents.deck.models import FewShot, SlideBrief
from decks.models.review import Finding
from decks.models.theme import TOKEN_ROLES
from decks.prompting.services import PromptTemplates
from decks.slides.models import Issue

TEMPLATE_DIR = Path(__file__).parent / "templates"


class DeckPrompts:
    """The prompts of the deck agent, the slide writer and the slide reviewer."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    def deck(self, *, uploads: str) -> str:
        return self._templates.render("deck.j2", uploads=uploads)

    def writer(self, examples: list[FewShot]) -> str:
        tokens = [{"name": name, "role": role} for name, role in TOKEN_ROLES.items()]
        return self._templates.render("slide_writer.j2", tokens=tokens, examples=examples).rstrip()

    def slide(self, brief: SlideBrief) -> str:
        return self._templates.render("slide_brief.j2", brief=brief)

    def retry(self, issues: list[Issue]) -> str:
        return self._templates.render("slide_retry.j2", issues=issues)

    def decision(self, question: str, answers: Sequence[str], text: str) -> str:
        return self._templates.render("decision.j2", question=question, answers=answers, text=text)

    @property
    def reviewer(self) -> str:
        return self._templates.render("slide_reviewer.j2")

    def review(self, brief: str, html: str) -> str:
        return self._templates.render("slide_review.j2", brief=brief, html=html)

    def review_again(self, changes: str, findings: list[Finding]) -> str:
        return self._templates.render("slide_review_again.j2", changes=changes, findings=findings)
