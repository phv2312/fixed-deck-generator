from typing import Literal

from pydantic import BaseModel, Field


class Axis(BaseModel):
    label: str = Field(description="Axis title shown along the axis.")
    min: float | None = Field(
        default=None,
        description=(
            "Lower bound of the axis scale. If you omit it, the slide derives it from the data."
        ),
    )
    max: float | None = Field(
        default=None,
        description=(
            "Upper bound of the axis scale. If you omit it, the slide derives it from the data."
        ),
    )


class BubbleItem(BaseModel):
    name: str = Field(description="Label shown next to the bubble.")
    x: float = Field(description="Horizontal value of the bubble.")
    y: float = Field(description="Vertical value of the bubble.")
    size: float = Field(description="Size weight of the bubble. Larger values draw larger bubbles.")


class BubbleSlide(BaseModel):
    type: Literal["bubble"] = Field(
        default="bubble", description="Slide type discriminator. The value is always 'bubble'."
    )
    title: str = Field(description="Slide headline.")
    items: list[BubbleItem] = Field(description="Bubbles to plot.")
    x_axis: Axis | str = Field(
        description="Horizontal axis: structured Axis settings, or a plain axis label string."
    )
    y_axis: Axis | str = Field(
        description="Vertical axis: structured Axis settings, or a plain axis label string."
    )
    split: tuple[float, float] | None = Field(
        default=None,
        description=(
            "Optional (x, y) split values for the dashed quadrant lines. The slide shades "
            "the top-right quadrant."
        ),
    )
    size_label: str | float | None = Field(
        default=None, description="Label for the bubble-size legend, e.g. a unit or scale note."
    )
    highlight: int | None = Field(
        default=None, description="0-based index into items drawn in the primary color."
    )
