from typing import Literal, Self

from pydantic import Field, model_validator

from decks.builders.slides import SourcedSlide
from decks.models.base import Text
from decks.models.exceptions import TableHighlightRangeError, TableRowWidthError


class TableSlide(SourcedSlide):
    type: Literal["table"] = Field(
        default="table", description="Slide type discriminator. The value is always 'table'."
    )
    header: list[Text] = Field(min_length=2, max_length=7, description="Column headers.")
    rows: list[list[Text]] = Field(
        min_length=2,
        max_length=9,
        description="Table rows, each with one cell per header. Use between 2 and 9 rows.",
    )
    align: list[Literal["left", "center", "right"]] | None = Field(
        default=None,
        description="Per-column alignment. The default is numbers right and text left.",
    )
    highlight_row: int | None = Field(default=None, description="0-based row index to emphasise.")
    highlight_col: int | None = Field(
        default=None, description="0-based column index to emphasise."
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        n = len(self.header)
        if any(len(r) != n for r in self.rows):
            raise TableRowWidthError(n)
        if self.align is not None and len(self.align) != n:
            raise TableRowWidthError(n)
        for field, index, size in (
            ("highlight_row", self.highlight_row, len(self.rows)),
            ("highlight_col", self.highlight_col, n),
        ):
            if index is not None and not 0 <= index < size:
                raise TableHighlightRangeError(field, index, size - 1)
        return self
