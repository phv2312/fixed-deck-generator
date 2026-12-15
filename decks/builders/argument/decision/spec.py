from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class Option(BaseModel):
    name: Text = Field(description="Name of the option.")
    summary: Text = Field(description="What the option is, in one sentence.")
    pros: list[Text] = Field(
        min_length=1, max_length=3, description="Reasons for the option, each with a fact."
    )
    cons: list[Text] = Field(
        min_length=1, max_length=3, description="Costs or risks of the option, each with a fact."
    )


class DecisionSlide(FramedSlide):
    type: Literal["decision"] = Field(
        default="decision", description="Slide type discriminator. The value is always 'decision'."
    )
    options: list[Option] = Field(
        min_length=2, max_length=4, description="The options that were weighed, 2 to 4."
    )
    recommended: int = Field(description="0-based index of the option that you recommend.")
