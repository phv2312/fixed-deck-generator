from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class Axis(BaseModel):
    label: Text = Field(description="What the axis measures, such as 'Effort'.")
    low: Text = Field(description="Meaning of the low end, such as 'small'.")
    high: Text = Field(description="Meaning of the high end, such as 'large'.")


class Item(BaseModel):
    label: Text = Field(description="Name of the item.")
    x: float = Field(ge=0, le=10, description="Position on the horizontal axis, 0 to 10.")
    y: float = Field(ge=0, le=10, description="Position on the vertical axis, 0 to 10.")


class MatrixSlide(FramedSlide):
    type: Literal["matrix"] = Field(
        default="matrix", description="Slide type discriminator. The value is always 'matrix'."
    )
    x_axis: Axis = Field(description="The horizontal axis.")
    y_axis: Axis = Field(description="The vertical axis.")
    items: list[Item] = Field(
        min_length=2, max_length=8, description="The things to place, 2 to 8."
    )
    quadrants: list[Text] | None = Field(
        default=None,
        min_length=4,
        max_length=4,
        description="Optional quadrant names: top left, top right, bottom left, bottom right.",
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the item that you pick."
    )
