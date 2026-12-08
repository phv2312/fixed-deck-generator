from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.layout.shared import Lines, Txt


class TitleSlide(BaseModel):
    type: Literal["title"] = Field(
        default="title", description="Slide type discriminator. The value is always 'title'."
    )
    title: str = Field(description="Slide headline.")
    subtitle: Lines | None = Field(default=None, description="Optional subtitle lines.")
    meta: Lines | None = Field(
        default=None, description="Optional metadata lines, e.g. date or author."
    )
    image: Txt | None = Field(
        default=None, description="Optional image path or URL shown on the right half."
    )
