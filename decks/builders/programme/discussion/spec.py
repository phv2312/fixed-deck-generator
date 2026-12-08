from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class DiscussionSlide(BaseModel):
    type: Literal["discussion"] = Field(
        default="discussion",
        description=("Slide type discriminator. The value is always 'discussion'."),
    )
    title: str = Field(description="Slide headline.")
    question: Text = Field(description="Discussion question.")
    prompts: TextList = Field(default=[], description="Optional discussion prompts.")
    timebox: Text | None = Field(default=None, description="Optional timebox, e.g. '15 min'.")
