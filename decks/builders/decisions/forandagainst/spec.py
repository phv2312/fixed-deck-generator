from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class ForAgainstSlide(BaseModel):
    type: Literal["forandagainst"] = Field(
        default="forandagainst",
        description=("Slide type discriminator. The value is always 'forandagainst'."),
    )
    title: str = Field(description="Slide headline.")
    for_: TextList = Field(alias="for", description="Arguments in favour.")
    against: TextList = Field(description="Arguments against.")
    for_label: Text = Field(
        default="For", description="Heading for the 'for' column, e.g. 'Do' or 'Pros'."
    )
    against_label: Text = Field(
        default="Against",
        description="Heading for the 'against' column, e.g. 'Don't' or 'Cons'.",
    )
    verdict: Text | None = Field(default=None, description="Optional conclusion line.")

    model_config = {"populate_by_name": True}
