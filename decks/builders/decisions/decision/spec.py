from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class Figure(BaseModel):
    figure: Text = Field(description="Large figure value.")
    label: Text = Field(description="Caption under the figure.")


class DecisionSlide(BaseModel):
    type: Literal["decision"] = Field(
        default="decision", description="Slide type discriminator. The value is always 'decision'."
    )
    title: str = Field(description="Slide headline.")
    question: Text = Field(description="The decision question.")
    recommendation: Text = Field(description="Recommended course of action.")
    reasons: TextList = Field(default=[], description="Reasons supporting the recommendation.")
    figures: list[Figure] = Field(
        default=[], max_length=3, description="Supporting figures, at most 3."
    )
    otherwise: Text | None = Field(default=None, description="Consequence of taking no action.")
