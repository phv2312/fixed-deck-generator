from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.decisions.exceptions import (
    RaciAccountableCountError,
    RaciAssignmentCountError,
    RaciInvalidAssignmentError,
)
from decks.models.base import Text, TextList


class Activity(BaseModel):
    name: Text = Field(description="Activity name.")
    assignments: list[str] = Field(
        description="One R/A/C/I assignment per role. Use a blank string for no assignment."
    )


class RaciSlide(BaseModel):
    type: Literal["raci"] = Field(
        default="raci", description="Slide type discriminator. The value is always 'raci'."
    )
    title: str = Field(description="Slide headline.")
    roles: TextList = Field(min_length=2, max_length=8, description="Role names, between 2 and 8.")
    activities: list[Activity] = Field(
        min_length=1, max_length=12, description="Activities, between 1 and 12."
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        for a in self.activities:
            if len(a.assignments) != len(self.roles):
                raise RaciAssignmentCountError(a.name, len(self.roles))
            cells = [x.strip().upper() for x in a.assignments]
            if any(c not in ("", "R", "A", "C", "I", "A/R", "R/A") for c in cells):
                raise RaciInvalidAssignmentError(a.name)
            if sum("A" in c for c in cells) != 1:
                raise RaciAccountableCountError(a.name)
        return self
