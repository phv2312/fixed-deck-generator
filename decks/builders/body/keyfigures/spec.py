from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Tile(BaseModel):
    figure: Text = Field(description="Headline figure.")
    label: Text = Field(description="Caption under the figure.")
    caption: Text | None = Field(default=None, description="Optional supporting caption.")


class KeyFiguresSlide(BaseModel):
    type: Literal["keyfigures"] = Field(
        default="keyfigures",
        description=("Slide type discriminator. The value is always 'keyfigures'."),
    )
    title: str = Field(description="Slide headline.")
    tiles: list[Tile] = Field(
        min_length=2, max_length=6, description="Figure tiles, between 2 and 6."
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the tile to emphasise."
    )
