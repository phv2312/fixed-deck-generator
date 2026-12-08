from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Stage(BaseModel):
    label: Text = Field(description="Stage label.")
    value: Text | None = Field(default=None, description="Value shown for the stage.")
    text: Text | None = Field(default=None, description="Supporting text for the stage.")


class FunnelSlide(BaseModel):
    type: Literal["funnel"] = Field(
        default="funnel", description="Slide type discriminator. The value is always 'funnel'."
    )
    title: str = Field(description="Slide headline.")
    stages: list[Stage] = Field(
        min_length=2, max_length=6, description="Funnel stages, between 2 and 6, widest first."
    )
    highlight: int | None = Field(
        default=None,
        description="0-based index of the stage to emphasise. The default is the last stage.",
    )
