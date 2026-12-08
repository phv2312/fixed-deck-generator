from pathlib import Path

from decks.models.upload import UploadManifest
from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class UploadPrompts:
    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    @property
    def describe(self) -> str:
        return self._templates.render("describe.j2")

    def listing(self, uploads: list[UploadManifest]) -> str:
        return self._templates.render("listing.j2", uploads=uploads)
