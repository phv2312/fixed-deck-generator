"""family=pictures: a slide around one picture, such as an architecture diagram or a mockup."""

from decks.builders.base import BaseBuilder

from .figure.builder import FigureBuilder

FAMILY = "pictures"
BUILDERS: list[type[BaseBuilder]] = [FigureBuilder]
