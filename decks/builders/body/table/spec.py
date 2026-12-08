from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.body.exceptions import TableAlignLengthError
from decks.models.base import Text
from decks.models.exceptions import TableRowWidthError


class TableSlide(BaseModel):
    type: Literal["table"] = Field(
        default="table", description="Slide type discriminator. The value is always 'table'."
    )
    title: str = Field(description="Slide headline.")
    header: list[Text] = Field(description="Column headers.")
    rows: list[list[Text]] = Field(
        min_length=1,
        max_length=16,
        description="Table rows, each with one cell per header. Use between 1 and 16 rows.",
    )
    align: list[Literal["left", "center", "right"]] | None = Field(
        default=None,
        description="Per-column alignment. The default is numbers right and text left.",
    )
    highlight_row: int | None = Field(default=None, description="0-based row index to emphasise.")
    highlight_col: int | None = Field(
        default=None, description="0-based column index to emphasise."
    )
    note: Text | None = Field(default=None, description="Optional footnote.")

    @model_validator(mode="after")
    def _check(self) -> Self:
        n = len(self.header)
        if any(len(r) != n for r in self.rows):
            raise TableRowWidthError(n)
        if self.align is not None and len(self.align) != n:
            raise TableAlignLengthError(n)
        return self
