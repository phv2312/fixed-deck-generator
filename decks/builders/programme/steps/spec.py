from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Step(BaseModel):
    head: Text = Field(description="Step heading.")
    text: Text | None = Field(default=None, description="Supporting text for the step.")
    owner: Text | None = Field(default=None, description="Responsible owner.")
    date: Text | None = Field(default=None, description="Target date.")
    done: bool = Field(default=False, description="Whether the step is complete.")


class StepsSlide(BaseModel):
    type: Literal["steps"] = Field(
        default="steps", description="Slide type discriminator. The value is always 'steps'."
    )
    title: str = Field(description="Slide headline.")
    steps: list[Step] = Field(min_length=1, max_length=8, description="Steps, between 1 and 8.")
    ask: Text | None = Field(default=None, description="Optional 'ask' callout.")
