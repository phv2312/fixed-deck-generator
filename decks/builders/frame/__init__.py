"""family=frame: the slides that open, divide and close a deck. They carry no takeaway banner."""

from decks.builders.base import BaseBuilder

from .chapter.builder import ChapterBuilder
from .closing.builder import ClosingBuilder
from .cover.builder import CoverBuilder

FAMILY = "frame"
BUILDERS: list[type[BaseBuilder]] = [CoverBuilder, ChapterBuilder, ClosingBuilder]
