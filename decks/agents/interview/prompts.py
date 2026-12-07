from pathlib import Path

from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class InterviewPrompts:
    """Render the system prompt of the interview agent."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    def interview(self, *, catalog: str, state: str) -> str:
        """System prompt of the interview agent, with the slide catalog and the plan state."""
        return self._templates.render("interview.j2", catalog=catalog, state=state)
