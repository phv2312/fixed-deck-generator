from decks.builders.deck_spec import DeckSpec
from decks.models.slides import Deck, Slide
from decks.models.theme import FONT, THEMES

from . import argument, data, diagram, frame, pictures
from .base import BaseBuilder
from .registry import RegisteredBuilder, Registry

__all__ = [
    "FAMILIES",
    "REGISTRY",
    "BaseBuilder",
    "RegisteredBuilder",
    "Registry",
    "build_deck",
]

FAMILIES = [frame, argument, data, diagram, pictures]

REGISTRY = Registry(FAMILIES)


def build_deck(spec: DeckSpec) -> Deck:
    slides = []
    for slide_spec in spec.slides:
        registered = REGISTRY[slide_spec.type]
        slides.append(
            Slide(
                family=registered.family,
                kind=slide_spec.type,
                elements=registered.builder.build(slide_spec),
            )
        )
    return Deck(theme=spec.theme, palette=THEMES[spec.theme], font=FONT, slides=slides)
