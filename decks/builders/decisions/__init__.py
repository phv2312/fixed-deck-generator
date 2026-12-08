"""family=decisions: Options, assessments and decisions."""

from decks.builders.base import BaseBuilder

from .decision.builder import DecisionBuilder
from .evaluation.builder import EvaluationBuilder
from .forandagainst.builder import ForAgainstBuilder
from .options.builder import OptionsBuilder
from .raci.builder import RaciBuilder
from .scorecard.builder import ScorecardBuilder
from .swot.builder import SwotBuilder

FAMILY = "decisions"
BUILDERS: list[type[BaseBuilder]] = [
    DecisionBuilder,
    EvaluationBuilder,
    ForAgainstBuilder,
    OptionsBuilder,
    RaciBuilder,
    ScorecardBuilder,
    SwotBuilder,
]
