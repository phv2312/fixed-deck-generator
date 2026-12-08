from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.layout.shared import Lines


class ChapterSlide(BaseModel):
    type: Literal["chapter"] = Field(
        default="chapter", description="Slide type discriminator. The value is always 'chapter'."
    )
    title: str = Field(description="Chapter title.")
    number: Lines = Field(
        description=(
            "Chapter number. The value 2 renders as '02'. The slide joins a list with spaces."
        )
    )
