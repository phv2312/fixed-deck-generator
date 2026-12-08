from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.layout.shared import Lines


class ContentSlide(BaseModel):
    type: Literal["content"] = Field(
        default="content", description="Slide type discriminator. The value is always 'content'."
    )
    title: str = Field(description="Slide headline.")
    body: Lines = Field(description="Body text. Use a string or a list of lines.")
    lead: Lines | None = Field(
        default=None, description="Optional lead-in text. Use a string or a list of lines."
    )
    small: bool = Field(default=False, description="Use smaller body text to fit more content.")
    box: Lines | None = Field(
        default=None,
        description="Optional highlighted 'one thing to remember' box on the right.",
    )
