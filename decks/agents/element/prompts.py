from pathlib import Path

from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class ElementPrompts:
    """Render the system prompts of the element edit agents."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    def element(self, kind: str, **context: object) -> str:
        """System prompt of the agent that edits one element of ``kind``: table, chart or image."""
        return self._templates.render(f"element_{kind}.j2", **context)
