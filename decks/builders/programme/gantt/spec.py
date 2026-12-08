from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.programme.exceptions import GanttRangeError
from decks.models.base import Text, TextList


class GanttRow(BaseModel):
    name: Text = Field(description="Row name.")
    start: float = Field(description="0-based index of the first period.")
    end: float = Field(
        description=(
            "0-based index of the last period, inclusive. The bar covers start through end + 1."
        )
    )
    group: Text | None = Field(default=None, description="Optional group label.")
    progress: float | None = Field(
        default=None, ge=0, le=100, description="Optional completion percentage, 0-100."
    )


class GanttMilestone(BaseModel):
    label: Text = Field(description="GanttMilestone label.")
    at: float = Field(
        description=("Position in periods. The value 0 is the start of the first period.")
    )


class GanttSlide(BaseModel):
    type: Literal["gantt"] = Field(
        default="gantt", description="Slide type discriminator. The value is always 'gantt'."
    )
    title: str = Field(description="Slide headline.")
    periods: TextList = Field(
        min_length=2, max_length=24, description="Period labels, between 2 and 24."
    )
    rows: list[GanttRow] = Field(
        min_length=1, max_length=14, description="Gantt rows, between 1 and 14."
    )
    milestones: list[GanttMilestone] = Field(default=[], description="Optional milestones.")
    today: float | None = Field(default=None, description="Optional 'today' position in periods.")

    @model_validator(mode="after")
    def _check(self) -> Self:
        n = len(self.periods)
        for r in self.rows:
            if not (0 <= r.start <= r.end < n):
                raise GanttRangeError(r.name, n)
        return self
