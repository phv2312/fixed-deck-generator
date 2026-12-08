from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class Pillar(BaseModel):
    head: Text = Field(description="Pillar heading.")
    items: TextList = Field(default=[], description="Items supporting the pillar.")


class PillarsSlide(BaseModel):
    type: Literal["pillars"] = Field(
        default="pillars", description="Slide type discriminator. The value is always 'pillars'."
    )
    title: str = Field(description="Slide headline.")
    roof: Text = Field(description="Text on the roof of the structure.")
    pillars: list[Pillar] = Field(
        min_length=3, max_length=5, description="Pillars, between 3 and 5."
    )
    foundation: Text | None = Field(default=None, description="Optional foundation text.")
