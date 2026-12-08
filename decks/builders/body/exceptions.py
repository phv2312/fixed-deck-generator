from dataclasses import dataclass

from decks.models.exceptions import ModelError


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
class TableAlignLengthError(ModelError):
    TEMPLATE = "table: align needs {columns} entries"
    columns: int
