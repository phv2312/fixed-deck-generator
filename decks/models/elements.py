"""Positioned elements. All coordinates are absolute slide pixels (top-left origin).
Colors are theme tokens (e.g. "primary") or hex strings ("#RRGGBB")."""

import re
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.models.chart import ChartSpec
from decks.models.exceptions import (
    PictureSourceIdError,
    TableColumnIndexError,
    TableHeaderRowError,
    TableHighlightRangeError,
    TableListLengthError,
    TableRowIndexError,
    TableRowWidthError,
    TableSizeError,
)

MAX_TABLE_ROWS, MAX_TABLE_COLUMNS = 40, 12

# A project picture: `v<n>` comes from the visual agent, `u<n>` from an upload of the user.
PICTURE_PATH = re.compile(r"(?:^|/)assets/(?:(v\d+)\.png|(u\d+)\.(?:png|jpg))$")
BULLET = "• "  # a text line that starts with this is a list item; the renderer hangs its wraps


class _Box(BaseModel):
    id: str = ""
    x: float
    y: float
    w: float
    h: float


class Text(_Box):
    type: Literal["text"] = "text"
    text: str
    font_size: float = 16
    bold: bool = False
    color: str = "text"
    align: Literal["left", "center", "right"] = "left"
    valign: Literal["top", "middle", "bottom"] = "top"
    mono: bool = False
    italic: bool = False
    underline: bool = False
    font_family: str | None = None


class Shape(_Box):
    type: Literal["shape"] = "shape"
    shape: Literal["rect", "ellipse"] = "rect"
    fill: str | None = None
    stroke: str | None = None
    stroke_width: float = 1
    opacity: float = 1.0
    dash: bool = False
    radius: float = 0  # corner radius for rect


class ImageSource(BaseModel):
    """Where a picture came from. A kind of source has one handler that can edit it.

    ``visual`` is a picture that the visual agent made: ``id`` is its asset id, such as ``v3``.
    ``upload`` is a picture that the user uploaded: ``id`` is such as ``u2``.
    """

    kind: Literal["visual", "upload"]
    id: str = Field(pattern=r"^[uv]\d+$")

    @model_validator(mode="after")
    def _check_id(self) -> Self:
        if not self.id.startswith(self.kind[0]):
            raise PictureSourceIdError(self.kind, self.id)
        return self

    @classmethod
    def of_path(cls, path: str) -> "ImageSource | None":
        found = PICTURE_PATH.search(path)
        if found is None:
            return None
        visual, upload = found.groups()
        return cls(kind="visual", id=visual) if visual else cls(kind="upload", id=upload)


class Image(_Box):
    type: Literal["image"] = "image"
    src: str
    fit: Literal["cover", "contain"] = "cover"
    source: ImageSource | None = None

    @property
    def effective_source(self) -> ImageSource | None:
        """The source, or the one that the path of a project asset gives, for an older deck."""
        return self.source or ImageSource.of_path(self.src)


class Table(_Box):
    """A table. Every optional field keeps the plain grid look when it is left out.

    ``col_widths`` are fractions of ``w``. ``row_height`` is in px. ``highlight_row`` counts the
    rows after the header when ``header`` is true, else all rows. ``rules`` ``"lines"`` draws a
    heavy rule under the header and a hairline under each row, with no vertical lines.
    ``caption`` is a note under the table. It sits outside the box, so it follows the table.
    """

    type: Literal["table"] = "table"
    rows: list[list[str]]
    header: bool = True
    font_size: float = 14
    col_widths: list[float] | None = None
    align: list[Literal["left", "center", "right"]] | None = None
    row_height: float | None = None
    highlight_row: int | None = None
    highlight_col: int | None = None
    rules: Literal["grid", "lines"] = "grid"
    caption: str | None = None

    @property
    def columns(self) -> int:
        return len(self.rows[0]) if self.rows else 0

    @property
    def body_rows(self) -> int:
        return len(self.rows) - (1 if self.header and self.rows else 0)

    def with_row_inserted(self, index: int, cells: list[str]) -> "Table":
        """Return a copy with a row at ``index``, counted over all rows, the header too.

        The row goes before the row that is at ``index``. ``index`` equal to the number of rows
        adds it at the end. The highlighted row moves down when the new row is above it.
        """
        if not 0 <= index <= len(self.rows):
            raise TableRowIndexError(index, len(self.rows))
        if self.header and index == 0:
            raise TableHeaderRowError
        body = index - self._offset
        highlight = self.highlight_row
        if highlight is not None and body <= highlight:
            highlight += 1
        rows = [*self.rows[:index], list(cells), *self.rows[index:]]
        return self._revised(rows, highlight)

    def with_row_deleted(self, index: int) -> "Table":
        """Return a copy without the row at ``index``, counted over all rows, the header too.

        The highlighted row moves up when the deleted row is above it. It is cleared when it is
        the deleted row.
        """
        if not 0 <= index < len(self.rows):
            raise TableRowIndexError(index, len(self.rows) - 1)
        if self.header and index == 0:
            raise TableHeaderRowError
        body = index - self._offset
        highlight = self.highlight_row
        if highlight is not None:
            highlight = None if highlight == body else highlight - (1 if highlight > body else 0)
        rows = [*self.rows[:index], *self.rows[index + 1 :]]
        return self._revised(rows, highlight)

    def with_cell(self, row: int, col: int, text: str) -> "Table":
        if not 0 <= row < len(self.rows):
            raise TableRowIndexError(row, len(self.rows) - 1)
        if not 0 <= col < self.columns:
            raise TableColumnIndexError(col, self.columns - 1)
        rows = [list(r) for r in self.rows]
        rows[row][col] = text
        return self._revised(rows, self.highlight_row)

    @property
    def _offset(self) -> int:
        return 1 if self.header else 0

    def _revised(self, rows: list[list[str]], highlight_row: int | None) -> "Table":
        data = {**self.model_dump(), "rows": rows, "highlight_row": highlight_row}
        return type(self).model_validate(data)

    @model_validator(mode="after")
    def _check(self) -> Self:
        n = self.columns
        if not (1 <= len(self.rows) <= MAX_TABLE_ROWS and 1 <= n <= MAX_TABLE_COLUMNS):
            raise TableSizeError(len(self.rows), n, MAX_TABLE_ROWS, MAX_TABLE_COLUMNS)
        if any(len(row) != n for row in self.rows):
            raise TableRowWidthError(n)
        for field, value in (("col_widths", self.col_widths), ("align", self.align)):
            if value is not None and len(value) != n:
                raise TableListLengthError(field, n)
        for field, index, size in (
            ("highlight_row", self.highlight_row, self.body_rows),
            ("highlight_col", self.highlight_col, n),
        ):
            if index is not None and not 0 <= index < size:
                raise TableHighlightRangeError(field, index, size - 1)
        return self


DEFAULT_CHART = ChartSpec(type="column", categories=["A", "B", "C"], series=[3, 5, 4])


class Chart(_Box):
    """Native chart. The spec is the data. It is drawn from the spec each time, not stored.

    A chart element is a native chart: column, bar, line, doughnut or waterfall.
    """

    type: Literal["chart"] = "chart"
    spec: ChartSpec = Field(default=DEFAULT_CHART, description="Type, categories and series.")

    @model_validator(mode="before")
    @classmethod
    def _drop_legacy(cls, data: object) -> object:
        """Drop ``kind`` and ``data`` of a chart that an older version saved."""
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if k not in ("kind", "data")}
        return data


class Polygon(BaseModel):
    type: Literal["polygon"] = "polygon"
    id: str = ""
    points: list[tuple[float, float]]
    fill: str | None = None
    stroke: str | None = None
    stroke_width: float = 1
    opacity: float = 1.0
    dash: bool = False


class Line(BaseModel):
    type: Literal["line"] = "line"
    id: str = ""
    x1: float
    y1: float
    x2: float
    y2: float
    color: str = "grid"
    width: float = 1
    dash: bool = False
    arrow: bool = False  # arrowhead at (x2, y2)


class Group(BaseModel):
    """Logical grouping only; children keep absolute slide coordinates."""

    type: Literal["group"] = "group"
    id: str = ""
    name: str = ""
    children: list["Element"] = Field(default_factory=list)


Element = Annotated[
    Text | Shape | Image | Table | Chart | Polygon | Line | Group,
    Field(discriminator="type"),
]
Group.model_rebuild()
