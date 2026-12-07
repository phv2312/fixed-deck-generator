from pathlib import Path

from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class DeckPrompts:
    """Render the system prompts of the deck and fill agents."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    @property
    def fill(self) -> str:
        """System prompt of a fill agent, which fills the parameters of one slide."""
        return self._templates.render("fill.j2")

    @property
    def deck(self) -> str:
        """System prompt of the deck agent."""
        return self._templates.render("deck.j2")
