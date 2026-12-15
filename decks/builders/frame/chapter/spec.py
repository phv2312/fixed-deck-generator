from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class ChapterSlide(BaseModel):
    type: Literal["chapter"] = Field(
        default="chapter", description="Slide type discriminator. The value is always 'chapter'."
    )
    title: str = Field(description="Name of the chapter, or 'Agenda' for the agenda slide.")
    number: Text | None = Field(
        default=None, description="Chapter number, such as '2'. Leave it out for an agenda."
    )
    items: list[Text] = Field(
        default=[],
        max_length=6,
        description=(
            "The questions or topics of this chapter, up to 6. With no number they form the "
            "agenda of the deck."
        ),
    )
