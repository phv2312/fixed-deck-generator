from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class Card(BaseModel):
    heading: Text = Field(description="Short name of the item, 1 to 4 words.")
    text: Text = Field(description="One or two sentences with a concrete detail or example.")
    value: Text | None = Field(
        default=None, description="Optional figure shown large above the heading."
    )


class CardsSlide(FramedSlide):
    type: Literal["cards"] = Field(
        default="cards", description="Slide type discriminator. The value is always 'cards'."
    )
    cards: list[Card] = Field(
        min_length=2, max_length=6, description="The items, 2 to 6. They are peers, not a sequence."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the one card to fill with colour."
    )
