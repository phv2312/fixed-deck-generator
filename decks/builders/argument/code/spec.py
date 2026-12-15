from typing import Literal

from pydantic import Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class CodeSlide(FramedSlide):
    type: Literal["code"] = Field(
        default="code", description="Slide type discriminator. The value is always 'code'."
    )
    code: str = Field(
        description="The code, a command or a configuration. Use at most 16 lines of 60 characters."
    )
    language: Text | None = Field(
        default=None, description="Name of the language or tool, shown on the panel."
    )
    notes: list[Text] = Field(
        min_length=1,
        max_length=4,
        description="What to notice in the code, one short sentence each, in reading order.",
    )
