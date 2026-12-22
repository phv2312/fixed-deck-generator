from pydantic import BaseModel, Field

from decks.models.plan import PlannedSlideInput
from decks.models.slides import Deck


class SpawnOrder(BaseModel):
    """What the writers must do: every slide, some slides again, or new slides."""

    slide_ids: list[str] = Field(default_factory=list)  # empty with no new slide: every slide
    instruction: str = ""
    new_slides: list[PlannedSlideInput] = Field(default_factory=list)
    after_id: str | None = None
    request: str = ""  # the words of the user that asked for it

    @property
    def is_full(self) -> bool:
        return not (self.slide_ids or self.new_slides)

    def keeps(self, deck: Deck | None) -> list[str]:
        """The slides of ``deck`` that the user edited by hand and this order must leave.

        One is written again only when the order has words of the user, says what to change and
        names it. Naming every slide is a rebuild: an agent can do that on its own.
        """
        if deck is None:
            return []
        every = len(deck.slides) > 1 and {s.id for s in deck.slides} <= set(self.slide_ids)
        asked = self.request and self.instruction and not every
        return [i for i in deck.edited_ids if not (asked and i in self.slide_ids)]
