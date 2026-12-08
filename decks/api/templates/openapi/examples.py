from pathlib import Path
from typing import ClassVar

from decks.api.payloads import PageResponse
from decks.api.templates.payloads import TemplateResponse

EXAMPLES = Path(__file__).parent / "examples"


class TemplateExamples:
    """Response examples of the template endpoints. A wrong example fails at import."""

    LIST: ClassVar[PageResponse[TemplateResponse]] = PageResponse[
        TemplateResponse
    ].model_validate_json((EXAMPLES / "templates.json").read_text())
