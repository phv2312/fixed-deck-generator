from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class ProcessStep(BaseModel):
    head: Text = Field(description="Step heading.")
    items: TextList = Field(default=[], description="Supporting details for the step.")
    icon: Text | None = Field(default=None, description="Optional icon name.")
    period: Text | None = Field(
        default=None, description="Optional period or date label shown under the heading."
    )


class ProcessSlide(BaseModel):
    type: Literal["process"] = Field(
        default="process", description="Slide type discriminator. The value is always 'process'."
    )
    title: str = Field(description="Slide headline.")
    steps: list[ProcessStep] = Field(
        min_length=3, max_length=6, description="Process steps, between 3 and 6."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the step to emphasise."
    )
