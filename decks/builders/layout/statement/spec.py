from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

from decks.builders.layout.shared import Lines, Txt, _lines


class StatementSlide(BaseModel):
    type: Literal["statement"] = Field(
        default="statement",
        description=("Slide type discriminator. The value is always 'statement'."),
    )
    title: str = Field(description="Slide headline.")
    lead: Lines | None = Field(
        default=None, description="Optional lead-in text. Use a string or a list of lines."
    )
    points: Annotated[list[str], BeforeValidator(_lines)] = Field(
        default=[], max_length=3, description="Up to 3 supporting points."
    )
    figure: Lines | None = Field(default=None, description="Optional large figure.")
    label: Lines | None = Field(default=None, description="Optional label for the figure.")
    author: Txt | None = Field(
        default=None, description="Optional attribution. Use it when the title is a quotation."
    )
    image: Txt | None = Field(
        default=None, description="Optional background image path or URL, darkened under the text."
    )
