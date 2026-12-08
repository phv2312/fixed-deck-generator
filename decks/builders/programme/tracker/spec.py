from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class TrackerRow(BaseModel):
    stream: Text = Field(description="Workstream name.")
    owner: Text | None = Field(default=None, description="Owner.")
    state: Text = Field(description="Current state label.")
    percent: float | None = Field(
        default=None, ge=0, le=100, description="Completion percentage, 0-100."
    )
    next: Text | None = Field(default=None, description="Next step.")
    date: Text | None = Field(default=None, description="Next-step date.")


class TrackerSlide(BaseModel):
    type: Literal["tracker"] = Field(
        default="tracker", description="Slide type discriminator. The value is always 'tracker'."
    )
    title: str = Field(description="Slide headline.")
    rows: list[TrackerRow] = Field(
        min_length=1, max_length=10, description="Tracker rows, between 1 and 10."
    )
