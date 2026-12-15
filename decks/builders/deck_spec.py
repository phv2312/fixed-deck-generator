from typing import Annotated

from pydantic import BaseModel, Field

from decks.builders.argument.cards.spec import CardsSlide
from decks.builders.argument.claim.spec import ClaimSlide
from decks.builders.argument.code.spec import CodeSlide
from decks.builders.argument.compare.spec import CompareSlide
from decks.builders.argument.decision.spec import DecisionSlide
from decks.builders.data.chart.spec import ChartSlide
from decks.builders.data.table.spec import TableSlide
from decks.builders.diagram.breakdown.spec import BreakdownSlide
from decks.builders.diagram.flow.spec import FlowSlide
from decks.builders.diagram.funnel.spec import FunnelSlide
from decks.builders.diagram.matrix.spec import MatrixSlide
from decks.builders.frame.chapter.spec import ChapterSlide
from decks.builders.frame.closing.spec import ClosingSlide
from decks.builders.frame.cover.spec import CoverSlide
from decks.builders.pictures.figure.spec import FigureSlide
from decks.models.theme import ThemeName

SlideSpec = Annotated[
    # frame
    CoverSlide
    | ChapterSlide
    | ClosingSlide
    # argument
    | CardsSlide
    | ClaimSlide
    | CodeSlide
    | CompareSlide
    | DecisionSlide
    # data
    | ChartSlide
    | TableSlide
    # diagram
    | BreakdownSlide
    | FlowSlide
    | FunnelSlide
    | MatrixSlide
    # pictures
    | FigureSlide,
    Field(discriminator="type"),
]  # add more slide types here


class DeckSpec(BaseModel):
    """Input to stage 1."""

    theme: ThemeName = Field(
        default="green", description="Theme name controlling colors and fonts."
    )
    slides: list[SlideSpec] = Field(
        description=(
            "Ordered slides. Each slide has a type discriminator that matches a registered builder."
        )
    )
