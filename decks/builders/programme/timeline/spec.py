from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Milestone(BaseModel):
    date: Text = Field(description="Date or period label for the milestone.")
    label: Text | None = Field(default=None, description="Milestone heading.")
    detail: Text | None = Field(default=None, description="Supporting detail text.")
    icon: Text | None = Field(default=None, description="Optional icon name.")


class TimelineSlide(BaseModel):
    type: Literal["timeline"] = Field(
        default="timeline", description="Slide type discriminator. The value is always 'timeline'."
    )
    title: str = Field(description="Slide headline.")
    milestones: list[Milestone] = Field(
        min_length=2, max_length=10, description="Milestones in order, between 2 and 10."
    )
    today: int | None = Field(
        default=None,
        description="0-based index of the milestone that represents 'now'.",
    )
