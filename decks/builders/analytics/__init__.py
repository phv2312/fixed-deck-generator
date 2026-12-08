"""family=analytics: Charts and data-driven slides."""

from decks.builders.base import BaseBuilder

from .bubble.builder import BubbleBuilder
from .exhibit.builder import ExhibitBuilder
from .mekko.builder import MekkoBuilder
from .twocharts.builder import TwoChartsBuilder

FAMILY = "analytics"
BUILDERS: list[type[BaseBuilder]] = [
    BubbleBuilder,
    ExhibitBuilder,
    MekkoBuilder,
    TwoChartsBuilder,
]
