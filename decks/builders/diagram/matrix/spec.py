from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class MatrixAxis(BaseModel):
    low: Text | None = Field(default=None, description="Low-end axis label.")
    high: Text | None = Field(default=None, description="High-end axis label.")
    name: Text | None = Field(default=None, description="Axis name.")


class MatrixItem(BaseModel):
    label: Text = Field(description="Item label.")
    x: float = Field(description="Horizontal position.")
    y: float = Field(description="Vertical position.")


class MatrixSlide(BaseModel):
    type: Literal["matrix"] = Field(
        default="matrix", description="Slide type discriminator. The value is always 'matrix'."
    )
    title: str = Field(description="Slide headline.")
    x_axis: MatrixAxis = Field(description="Horizontal axis configuration.")
    y_axis: MatrixAxis = Field(description="Vertical axis configuration.")
    items: list[MatrixItem] = Field(
        min_length=1, max_length=12, description="Items to plot, between 1 and 12."
    )
    quadrants: TextList | None = Field(
        default=None,
        description="Optional quadrant labels in order [top-left, top-right, bottom-left, "
        "bottom-right].",
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the item to emphasise."
    )
    scale: tuple[float, float] = Field(
        default=(0, 10), description="(min, max) value range shared by the x and y axes."
    )
