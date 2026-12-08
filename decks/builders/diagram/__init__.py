"""family=diagram: Process and concept diagrams."""

from decks.builders.base import BaseBuilder

from .cycle.builder import CycleBuilder
from .drivertree.builder import DriverTreeBuilder
from .fishbone.builder import FishboneBuilder
from .funnel.builder import FunnelBuilder
from .layers.builder import LayersBuilder
from .matrix.builder import MatrixBuilder
from .org.builder import OrgBuilder
from .pillars.builder import PillarsBuilder
from .process.builder import ProcessBuilder
from .pyramid.builder import PyramidBuilder
from .swimlanes.builder import SwimlanesBuilder
from .venn.builder import VennBuilder

FAMILY = "diagram"
BUILDERS: list[type[BaseBuilder]] = [
    CycleBuilder,
    DriverTreeBuilder,
    FishboneBuilder,
    FunnelBuilder,
    LayersBuilder,
    MatrixBuilder,
    OrgBuilder,
    PillarsBuilder,
    ProcessBuilder,
    PyramidBuilder,
    SwimlanesBuilder,
    VennBuilder,
]
