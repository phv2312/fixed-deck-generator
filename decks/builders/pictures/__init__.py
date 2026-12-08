"""family=pictures: Slides built around a picture."""

from decks.builders.base import BaseBuilder

from .figure.builder import FigureBuilder
from .screenshot.builder import ScreenshotBuilder

FAMILY = "pictures"
BUILDERS: list[type[BaseBuilder]] = [
    FigureBuilder,
    ScreenshotBuilder,
]
