from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.body.exceptions import FromToShapeError
from decks.models.base import Text, TextList


class Side(BaseModel):
    head: Text = Field(description="Heading of this side.")
    items: TextList = Field(
        default=[],
        description=("Bullet items. Both sides need the same number of items, from 1 to 6."),
    )
    icon: Text | None = Field(default=None, description="Optional icon name.")


class FromToSlide(BaseModel):
    type: Literal["fromto"] = Field(
        default="fromto", description="Slide type discriminator. The value is always 'fromto'."
    )
    title: str = Field(description="Slide headline.")
    left: Side = Field(description="Starting-state side.")
    right: Side = Field(description="Target-state side.")

    @model_validator(mode="after")
    def _check(self) -> Self:
        if len(self.left.items) != len(self.right.items) or not 1 <= len(self.left.items) <= 6:
            raise FromToShapeError(len(self.left.items), len(self.right.items))
        return self
