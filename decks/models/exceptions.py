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
class OrgNeedsMembersError(ModelError):
    TEMPLATE = "org: needs members or groups"


@dataclass
class PyramidRingLevelsError(ModelError):
    TEMPLATE = "pyramid: style rings needs between 3 and 5 levels, got {count}"
    count: int


@dataclass
class SwimlaneUnknownLaneError(ModelError):
    TEMPLATE = "swimlanes: step '{step}' uses unknown lane '{lane}'"
    step: str
    lane: str


@dataclass
class SwimlaneLinkOutOfRangeError(ModelError):
    TEMPLATE = "swimlanes: link {source}->{target} outside steps 0..{last}"
    source: int
    target: int
    last: int


@dataclass
class ContactTooManyPeopleError(ModelError):
    TEMPLATE = "contact: cards take at most 6 people, got {count}; add a text for a team grid"
    count: int


@dataclass
class FromToShapeError(ModelError):
    TEMPLATE = "fromto: left and right need the same number (1-6) of items, got {left} and {right}"
    left: int
    right: int


@dataclass
class PanelsColumnsLimitError(ModelError):
    TEMPLATE = "panels: style columns takes at most 4 panels, got {count}"
    count: int


@dataclass
class PanelsIconsMinimumError(ModelError):
    TEMPLATE = "panels: style icons needs at least 2 panels, got {count}"
    count: int


@dataclass
class TableRowWidthError(ModelError):
    TEMPLATE = "table: every row needs {columns} cells"
    columns: int


@dataclass
class TableAlignLengthError(ModelError):
    TEMPLATE = "table: align needs {columns} entries"
    columns: int


@dataclass
class GanttRangeError(ModelError):
    TEMPLATE = "gantt: '{name}' must satisfy 0 <= start <= end < {periods}"
    name: str
    periods: int


@dataclass
class EvaluationCriteriaMismatchError(ModelError):
    TEMPLATE = "evaluation: scores needs one row per criterion, got {rows} rows for {criteria}"
    rows: int
    criteria: int


@dataclass
class EvaluationOptionMismatchError(ModelError):
    TEMPLATE = "evaluation: every scores row needs one cell per option, expected {options}"
    options: int


@dataclass
class RaciAssignmentCountError(ModelError):
    TEMPLATE = "raci: '{activity}' needs {roles} assignments"
    activity: str
    roles: int


@dataclass
class RaciInvalidAssignmentError(ModelError):
    TEMPLATE = "raci: '{activity}' has an assignment outside R/A/C/I"
    activity: str


@dataclass
class RaciAccountableCountError(ModelError):
    TEMPLATE = "raci: '{activity}' needs exactly one A"
    activity: str


@dataclass
class MekkoColumnLengthError(ModelError):
    TEMPLATE = "mekko: column '{column}' needs {expected} values"
    column: str
    expected: int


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
