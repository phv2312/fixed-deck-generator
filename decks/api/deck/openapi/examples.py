from pathlib import Path
from typing import ClassVar

from decks.api.deck.payloads import DeckResponse, EditResponse, SlideCreatedResponse, SlidesResponse

EXAMPLES = Path(__file__).parent / "examples"


class DeckExamples:
    """Response examples of the deck endpoints. A wrong example fails at import."""

    DECK: ClassVar[DeckResponse] = DeckResponse.model_validate_json(
        (EXAMPLES / "deck.json").read_text()
    )
    EDIT: ClassVar[EditResponse] = EditResponse.model_validate_json(
        (EXAMPLES / "edit.json").read_text()
    )
    SLIDE_CREATED: ClassVar[SlideCreatedResponse] = SlideCreatedResponse.model_validate_json(
        (EXAMPLES / "slide_created.json").read_text()
    )
    SLIDES: ClassVar[SlidesResponse] = SlidesResponse.model_validate_json(
        (EXAMPLES / "slides.json").read_text()
    )
