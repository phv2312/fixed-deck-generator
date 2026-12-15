"""family=argument: slides that make a claim, set options side by side or show a piece of code."""

from decks.builders.base import BaseBuilder

from .cards.builder import CardsBuilder
from .claim.builder import ClaimBuilder
from .code.builder import CodeBuilder
from .compare.builder import CompareBuilder
from .decision.builder import DecisionBuilder

FAMILY = "argument"
BUILDERS: list[type[BaseBuilder]] = [
    CardsBuilder,
    ClaimBuilder,
    CodeBuilder,
    CompareBuilder,
    DecisionBuilder,
]
