from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class TermLine(BaseModel):
    text: Text = Field(description="Line text.")
    kind: Literal["command", "output", "comment"] = Field(
        default="output", description="Line style: command, output, or comment."
    )


class TerminalSlide(BaseModel):
    type: Literal["terminal"] = Field(
        default="terminal", description="Slide type discriminator. The value is always 'terminal'."
    )
    title: str = Field(description="Slide headline.")
    lines: list[TermLine] = Field(
        min_length=1, max_length=14, description="Terminal lines, between 1 and 14."
    )
