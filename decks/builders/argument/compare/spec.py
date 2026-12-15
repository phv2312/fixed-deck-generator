from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class Side(BaseModel):
    heading: Text = Field(description="Name of this side, such as 'Before' or 'Option A'.")
    points: list[Text] = Field(
        min_length=2,
        max_length=5,
        description="Facts about this side. Use the same aspects in the same order on both sides.",
    )


class CompareSlide(FramedSlide):
    type: Literal["compare"] = Field(
        default="compare", description="Slide type discriminator. The value is always 'compare'."
    )
    left: Side = Field(description="The first side.")
    right: Side = Field(description="The second side. With style 'shift' it is the new state.")
    style: Literal["versus", "shift"] = Field(
        default="versus",
        description="'versus' sets two peers apart. 'shift' shows a change from left to right.",
    )
    winner: Literal["left", "right"] | None = Field(
        default=None,
        description="The side to fill with colour. With style 'shift' the default is right.",
    )
