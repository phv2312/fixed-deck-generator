"""Errors raised by the slide parameter models.

``ModelError`` derives from ``ValueError``. Pydantic turns a ``ValueError`` raised in a
validator into a ``ValidationError``, so bad input still fails validation.
"""

from dataclasses import dataclass, fields
from typing import ClassVar


@dataclass
class ModelError(ValueError):
    TEMPLATE: ClassVar[str] = "model error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class TableRowWidthError(ModelError):
    TEMPLATE = "table: every row needs {columns} cells"
    columns: int


@dataclass
class ChartSeriesLengthError(ModelError):
    TEMPLATE = "chart: series '{series}' needs {expected} values"
    series: str
    expected: int


@dataclass
class TableSizeError(ModelError):
    TEMPLATE = (
        "table: needs 1 to {max_rows} rows and 1 to {max_columns} columns, got {rows} by {columns}"
    )
    rows: int
    columns: int
    max_rows: int
    max_columns: int


@dataclass
class TableListLengthError(ModelError):
    TEMPLATE = "table: {field} needs {columns} entries"
    field: str
    columns: int


@dataclass
class TableHighlightRangeError(ModelError):
    TEMPLATE = "table: {field} {index} is outside 0..{last}"
    field: str
    index: int
    last: int


@dataclass
class TableRowIndexError(ModelError):
    TEMPLATE = "table: row {index} is outside 0..{last}"
    index: int
    last: int


@dataclass
class TableHeaderRowError(ModelError):
    TEMPLATE = "table: the header row at index 0 cannot be deleted, and nothing goes before it"


@dataclass
class TableColumnIndexError(ModelError):
    TEMPLATE = "table: column {index} is outside 0..{last}"
    index: int
    last: int


@dataclass
class PictureSourceIdError(ModelError):
    TEMPLATE = "a {kind} picture cannot have the id {source_id}"
    kind: str
    source_id: str


@dataclass
class InvalidSlideCountError(ModelError):
    TEMPLATE = "slide_count {value} is not a positive whole number, such as 8"
    value: str


@dataclass
class InvalidThemeError(ModelError):
    TEMPLATE = "theme {theme} is not available, use one of: {allowed}"
    theme: str
    allowed: list[str]
