from typing import ClassVar

from decks.api.deck.payloads import DeckResponse, ElementAiEditResponse, SlideRefResponse


class DeckExamples:
    DECK: ClassVar[DeckResponse] = DeckResponse(
        revision=7,
        theme="green",
        slides=[SlideRefResponse(id="p1"), SlideRefResponse(id="p2")],
    )
    AI_EDIT: ClassVar[ElementAiEditResponse] = ElementAiEditResponse(
        outer_html='<div class="t">A shorter title</div>'
    )
