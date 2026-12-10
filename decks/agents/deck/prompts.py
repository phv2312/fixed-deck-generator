from pathlib import Path

from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class DeckPrompts:
    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    @property
    def fill(self) -> str:
        return self._templates.render("fill.j2")

    def deck(self, *, slides: list[str], uploads: str) -> str:
        return self._templates.render("deck.j2", slides=slides, uploads=uploads)
