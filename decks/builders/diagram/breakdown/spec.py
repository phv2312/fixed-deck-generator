from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import SourcedSlide
from decks.models.base import Text


class Part(BaseModel):
    label: Text = Field(description="Name of the part.")
    value: Text = Field(description="Its amount with a unit, such as '$400' or '38 ms'.")


class Branch(Part):
    parts: list[Part] = Field(
        default=[], max_length=3, description="Up to 3 parts that make up this branch."
    )


class BreakdownSlide(SourcedSlide):
    type: Literal["breakdown"] = Field(
        default="breakdown",
        description="Slide type discriminator. The value is always 'breakdown'.",
    )
    total: Part = Field(description="The whole: what is being split, with its value.")
    branches: list[Branch] = Field(
        min_length=2, max_length=4, description="The drivers of the total, 2 to 4. Values add up."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the branch that drives the result."
    )
