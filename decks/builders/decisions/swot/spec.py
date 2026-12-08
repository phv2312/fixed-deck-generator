from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import TextList


class SwotSlide(BaseModel):
    type: Literal["swot"] = Field(
        default="swot", description="Slide type discriminator. The value is always 'swot'."
    )
    title: str = Field(description="Slide headline.")
    strengths: TextList = Field(default=[], description="Strengths (internal, positive).")
    weaknesses: TextList = Field(default=[], description="Weaknesses (internal, negative).")
    opportunities: TextList = Field(default=[], description="Opportunities (external, positive).")
    threats: TextList = Field(default=[], description="Threats (external, negative).")
    highlight: Literal["strengths", "weaknesses", "opportunities", "threats"] | None = Field(
        default=None, description="Quadrant to emphasise."
    )
