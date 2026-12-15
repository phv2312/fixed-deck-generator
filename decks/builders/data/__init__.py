"""family=data: slides built around a table or a chart. The source of the numbers is required."""

from decks.builders.base import BaseBuilder

from .chart.builder import ChartBuilder
from .table.builder import TableBuilder

FAMILY = "data"
BUILDERS: list[type[BaseBuilder]] = [ChartBuilder, TableBuilder]
