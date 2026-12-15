from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class CoverSlide(BaseModel):
    type: Literal["cover"] = Field(
        default="cover", description="Slide type discriminator. The value is always 'cover'."
    )
    title: str = Field(
        description="The deck title. Name the question or the claim of the whole deck."
    )
    subtitle: Text | None = Field(
        default=None, description="One line that says what the deck shows or decides."
    )
    byline: Text | None = Field(
        default=None, description="Author, team or date, shown small at the foot."
    )
