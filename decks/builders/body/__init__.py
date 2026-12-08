"""family=body: Text, table, key-figure and terminal slides."""

from decks.builders.base import BaseBuilder

from .fromto.builder import FromToBuilder
from .glossary.builder import GlossaryBuilder
from .keyfigures.builder import KeyFiguresBuilder
from .panels.builder import PanelsBuilder
from .rows.builder import RowsBuilder
from .table.builder import TableBuilder
from .terminal.builder import TerminalBuilder

FAMILY = "body"
BUILDERS: list[type[BaseBuilder]] = [
    FromToBuilder,
    GlossaryBuilder,
    KeyFiguresBuilder,
    PanelsBuilder,
    RowsBuilder,
    TableBuilder,
    TerminalBuilder,
]
