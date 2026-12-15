"""family=diagram: slides drawn from structure: a flow, a matrix, a funnel, a breakdown."""

from decks.builders.base import BaseBuilder

from .breakdown.builder import BreakdownBuilder
from .flow.builder import FlowBuilder
from .funnel.builder import FunnelBuilder
from .matrix.builder import MatrixBuilder

FAMILY = "diagram"
BUILDERS: list[type[BaseBuilder]] = [BreakdownBuilder, FlowBuilder, FunnelBuilder, MatrixBuilder]
