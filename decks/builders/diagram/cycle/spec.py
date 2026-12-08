from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class CycleItem(BaseModel):
    label: Text = Field(description="Step label.")
    text: Text | None = Field(default=None, description="Supporting text for the step.")
    icon: Text | None = Field(default=None, description="Optional icon name.")


class CycleSlide(BaseModel):
    type: Literal["cycle"] = Field(
        default="cycle", description="Slide type discriminator. The value is always 'cycle'."
    )
    title: str = Field(description="Slide headline.")
    centre: Text = Field(description="Text in the centre of the cycle.")
    items: list[CycleItem] = Field(
        min_length=3, max_length=6, description="Cycle steps, between 3 and 6."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the step to emphasise."
    )
