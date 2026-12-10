from pathlib import Path

from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class InterviewPrompts:
    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    def interview(self, *, catalog: str, state: str, uploads: str) -> str:
        return self._templates.render("interview.j2", catalog=catalog, state=state, uploads=uploads)
