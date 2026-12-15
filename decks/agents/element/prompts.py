from pathlib import Path

from decks.agents.deck.prompts import DeckPrompts
from decks.prompting.services import PromptTemplates
from decks.slides.models import Issue

TEMPLATE_DIR = Path(__file__).parent / "templates"


class ElementPrompts:
    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    @property
    def edit(self) -> str:
        return self._templates.render("element_edit.j2")

    def request(self, *, outer_html: str, instruction: str, slide_context: str) -> str:
        return self._templates.render(
            "element_request.j2",
            outer_html=outer_html,
            instruction=instruction,
            slide_context=slide_context,
        )

    def retry(self, issues: list[Issue]) -> str:
        return DeckPrompts().retry(issues)
