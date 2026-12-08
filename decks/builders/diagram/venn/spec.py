from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class Circle(BaseModel):
    label: Text = Field(description="Circle label.")
    items: TextList = Field(default=[], description="Items belonging to this circle.")


class VennSlide(BaseModel):
    type: Literal["venn"] = Field(
        default="venn", description="Slide type discriminator. The value is always 'venn'."
    )
    title: str = Field(description="Slide headline.")
    circles: list[Circle] = Field(
        min_length=2, max_length=3, description="Circles, between 2 and 3."
    )
    overlap: Text = Field(description="Text for the shared overlap region.")
