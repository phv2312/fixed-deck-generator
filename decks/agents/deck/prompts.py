from pathlib import Path

from decks.agents.deck.models import FewShot, SlideBrief
from decks.models.theme import TOKEN_ROLES
from decks.prompting.services import PromptTemplates
from decks.slides.models import Issue

TEMPLATE_DIR = Path(__file__).parent / "templates"


class DeckPrompts:
    """The prompts of the deck agent, the slide writer and the slide critic."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    def deck(self, *, slides: list[str], uploads: str) -> str:
        return self._templates.render("deck.j2", slides=slides, uploads=uploads)

    def writer(self, examples: list[FewShot]) -> str:
        tokens = [{"name": name, "role": role} for name, role in TOKEN_ROLES.items()]
        return self._templates.render("slide_writer.j2", tokens=tokens, examples=examples).rstrip()

    def slide(self, brief: SlideBrief) -> str:
        return self._templates.render("slide_brief.j2", brief=brief)

    def retry(self, issues: list[Issue]) -> str:
        return self._templates.render("slide_retry.j2", issues=issues)

    @property
    def critic(self) -> str:
        return self._templates.render("slide_critic.j2")

    def review(self, brief: str) -> str:
        return self._templates.render("slide_review.j2", brief=brief)
