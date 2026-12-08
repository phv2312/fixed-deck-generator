from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class Option(BaseModel):
    name: Text = Field(description="Option name.")
    pros: TextList = Field(default=[], description="Advantages of the option.")
    cons: TextList = Field(default=[], description="Drawbacks of the option.")
    icon: Text | None = Field(default=None, description="Optional icon name.")


class OptionsSlide(BaseModel):
    type: Literal["options"] = Field(
        default="options", description="Slide type discriminator. The value is always 'options'."
    )
    title: str = Field(description="Slide headline.")
    options: list[Option] = Field(
        min_length=2, max_length=4, description="Options to compare, between 2 and 4."
    )
    recommended: int | None = Field(
        default=None, description="0-based index of the recommended option."
    )
