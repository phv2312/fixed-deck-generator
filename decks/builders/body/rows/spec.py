from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Row(BaseModel):
    label: Text = Field(description="Row heading.")
    text: Text | None = Field(default=None, description="Row body text.")
    icon: Text | None = Field(default=None, description="Optional icon name.")


class RowsSlide(BaseModel):
    type: Literal["rows"] = Field(
        default="rows", description="Slide type discriminator. The value is always 'rows'."
    )
    title: str = Field(description="Slide headline.")
    rows: list[Row] = Field(min_length=1, max_length=6, description="Rows, between 1 and 6.")
    highlight: int | None = Field(
        default=None, description="0-based index of the row to emphasise."
    )
    conclusion: Text | None = Field(
        default=None, description="Optional closing banner, executive-summary style."
    )
