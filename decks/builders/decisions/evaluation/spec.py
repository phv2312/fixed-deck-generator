from typing import Annotated, Literal, Self

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from decks.builders.decisions.exceptions import (
    EvaluationCriteriaMismatchError,
    EvaluationOptionMismatchError,
)
from decks.models.base import Text, TextList


class Cell(BaseModel):
    score: int = Field(ge=0, le=4, description="Harvey-ball fill from 0 (empty) to 4 (full).")
    note: str | None = Field(default=None, description="Optional note shown under the rating.")


def _cell(v: object) -> object:
    return {"score": v} if isinstance(v, (int, float)) else v


class EvaluationSlide(BaseModel):
    type: Literal["evaluation"] = Field(
        default="evaluation",
        description=("Slide type discriminator. The value is always 'evaluation'."),
    )
    title: str = Field(description="Slide headline.")
    criteria: TextList = Field(description="Evaluation criteria. Each criterion is one matrix row.")
    options: TextList = Field(description="Options to compare. Each option is one matrix column.")
    scores: list[list[Annotated[Cell, BeforeValidator(_cell)]]] = Field(
        description=(
            "Rating matrix indexed as scores[criterion][option]. Each cell is a Harvey-ball "
            "score or an object with a score and a note."
        )
    )
    recommended: int | None = Field(
        default=None,
        description=("0-based index of the recommended option. The slide shades its column."),
    )
    key: Text | None = Field(
        default=None, description="Legend text for the rating scale. It replaces the default."
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        if len(self.scores) != len(self.criteria):
            raise EvaluationCriteriaMismatchError(len(self.scores), len(self.criteria))
        if any(len(r) != len(self.options) for r in self.scores):
            raise EvaluationOptionMismatchError(len(self.options))
        return self
