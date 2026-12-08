from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.analytics.exceptions import MekkoColumnLengthError


class MekkoColumn(BaseModel):
    name: str = Field(description="Column label.")
    size: float = Field(
        description=(
            "Width weight of the column. The slide normalises the widths across all columns."
        )
    )
    values: list[float] = Field(
        description="Segment values, one per entry in parts. The slide normalises them to 100%."
    )


class MekkoSlide(BaseModel):
    type: Literal["mekko"] = Field(
        default="mekko", description="Slide type discriminator. The value is always 'mekko'."
    )
    title: str = Field(description="Slide headline.")
    columns: list[MekkoColumn] = Field(
        description="Columns, each with a width weight and one value per part."
    )
    parts: list[str] = Field(description="Segment labels, stacked top to bottom.")
    highlight: tuple[int, int] | None = Field(
        default=None, description="(column index, part index) pair to emphasise."
    )
    unit: str | float | None = Field(default=None, description="Unit of the column size values.")

    @model_validator(mode="after")
    def _check(self) -> Self:
        for c in self.columns:
            if len(c.values) != len(self.parts):
                raise MekkoColumnLengthError(c.name, len(self.parts))
        return self
