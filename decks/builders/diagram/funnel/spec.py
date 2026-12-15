from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import SourcedSlide
from decks.models.base import Text


class Stage(BaseModel):
    label: Text = Field(description="Stage name.")
    value: Text = Field(description="Count or amount that reaches this stage, such as '12,400'.")
    note: Text | None = Field(default=None, description="Why items drop out at this stage.")


class FunnelSlide(SourcedSlide):
    type: Literal["funnel"] = Field(
        default="funnel", description="Slide type discriminator. The value is always 'funnel'."
    )
    stages: list[Stage] = Field(
        min_length=2, max_length=6, description="Stages, widest first. Values must be comparable."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the stage to emphasise. Default: the last."
    )
