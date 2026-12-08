from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.diagram.exceptions import PyramidRingLevelsError
from decks.models.base import Text


class Level(BaseModel):
    label: Text = Field(description="Level name.")
    text: Text | None = Field(default=None, description="Supporting text for the level.")


class PyramidSlide(BaseModel):
    type: Literal["pyramid"] = Field(
        default="pyramid", description="Slide type discriminator. The value is always 'pyramid'."
    )
    title: str = Field(description="Slide headline.")
    levels: list[Level] = Field(
        min_length=2,
        max_length=6,
        description=(
            "Levels, between 2 and 6. A pyramid lists the top first. Rings list the core first, "
            "between 3 and 5."
        ),
    )
    style: Literal["pyramid", "rings"] = Field(
        default="pyramid",
        description="'pyramid' for stacked levels, or 'rings' for concentric rings around a core.",
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the ring to emphasise. Only for style rings."
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.style == "rings" and not 3 <= len(self.levels) <= 5:
            raise PyramidRingLevelsError(len(self.levels))
        return self
