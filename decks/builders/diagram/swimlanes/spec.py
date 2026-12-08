from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.diagram.exceptions import SwimlaneLinkOutOfRangeError, SwimlaneUnknownLaneError
from decks.models.base import Text, TextList


class LaneStep(BaseModel):
    lane: Text = Field(
        description=("Name of the lane that contains the step. The value must match one of lanes.")
    )
    label: Text = Field(description="Step label.")
    col: int = Field(ge=0, le=7, description="0-based column position, 0-7.")


class Link(BaseModel):
    from_: int = Field(alias="from", description="0-based index of the source step.")
    to: int = Field(description="0-based index of the target step.")
    model_config = {"populate_by_name": True}


class SwimlanesSlide(BaseModel):
    type: Literal["swimlanes"] = Field(
        default="swimlanes",
        description=("Slide type discriminator. The value is always 'swimlanes'."),
    )
    title: str = Field(description="Slide headline.")
    lanes: TextList = Field(min_length=2, max_length=5, description="Lane names, between 2 and 5.")
    steps: list[LaneStep] = Field(
        min_length=2, max_length=14, description="Steps, between 2 and 14."
    )
    links: list[Link] = Field(default=[], description="Optional links between step indices.")

    @model_validator(mode="after")
    def _check(self) -> Self:
        for s in self.steps:
            if s.lane not in self.lanes:
                raise SwimlaneUnknownLaneError(s.label, s.lane)
        n = len(self.steps)
        for link in self.links:
            if not (0 <= link.from_ < n and 0 <= link.to < n):
                raise SwimlaneLinkOutOfRangeError(link.from_, link.to, n - 1)
        return self
