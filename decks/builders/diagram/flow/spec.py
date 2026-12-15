from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class Step(BaseModel):
    label: Text = Field(description="Name of the step, 1 to 3 words.")
    detail: Text = Field(description="What happens in this step, with a concrete example.")
    metric: Text | None = Field(
        default=None, description="Optional time, size or count for the step, such as '120 ms'."
    )


class FlowSlide(FramedSlide):
    type: Literal["flow"] = Field(
        default="flow", description="Slide type discriminator. The value is always 'flow'."
    )
    steps: list[Step] = Field(
        min_length=3, max_length=6, description="Steps in order, 3 to 6. Use it for a process."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the step that matters most."
    )
    loop: Text | None = Field(
        default=None,
        description="Label of an arrow back from the last step to the first, such as 'retry'.",
    )
