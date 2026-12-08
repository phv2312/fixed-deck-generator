"""family=layout: Opening, divider, agenda, text and closing slides."""

from decks.builders.base import BaseBuilder

from .agenda.builder import AgendaBuilder
from .chapter.builder import ChapterBuilder
from .contact.builder import ContactBuilder
from .content.builder import ContentBuilder
from .statement.builder import StatementBuilder
from .title.builder import TitleBuilder

FAMILY = "layout"
BUILDERS: list[type[BaseBuilder]] = [
    AgendaBuilder,
    ChapterBuilder,
    ContactBuilder,
    ContentBuilder,
    StatementBuilder,
    TitleBuilder,
]
