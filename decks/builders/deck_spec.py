from typing import Annotated

from pydantic import BaseModel, Field

from decks.builders.analytics.bubble.spec import BubbleSlide
from decks.builders.analytics.exhibit.spec import ExhibitSlide
from decks.builders.analytics.mekko.spec import MekkoSlide
from decks.builders.analytics.twocharts.spec import TwoChartsSlide
from decks.builders.body.fromto.spec import FromToSlide
from decks.builders.body.glossary.spec import GlossarySlide
from decks.builders.body.keyfigures.spec import KeyFiguresSlide
from decks.builders.body.panels.spec import PanelsSlide
from decks.builders.body.rows.spec import RowsSlide
from decks.builders.body.table.spec import TableSlide
from decks.builders.body.terminal.spec import TerminalSlide
from decks.builders.decisions.decision.spec import DecisionSlide
from decks.builders.decisions.evaluation.spec import EvaluationSlide
from decks.builders.decisions.forandagainst.spec import ForAgainstSlide
from decks.builders.decisions.options.spec import OptionsSlide
from decks.builders.decisions.raci.spec import RaciSlide
from decks.builders.decisions.scorecard.spec import ScorecardSlide
from decks.builders.decisions.swot.spec import SwotSlide
from decks.builders.diagram.cycle.spec import CycleSlide
from decks.builders.diagram.drivertree.spec import DriverTreeSlide
from decks.builders.diagram.fishbone.spec import FishboneSlide
from decks.builders.diagram.funnel.spec import FunnelSlide
from decks.builders.diagram.layers.spec import LayersSlide
from decks.builders.diagram.matrix.spec import MatrixSlide
from decks.builders.diagram.org.spec import OrgSlide
from decks.builders.diagram.pillars.spec import PillarsSlide
from decks.builders.diagram.process.spec import ProcessSlide
from decks.builders.diagram.pyramid.spec import PyramidSlide
from decks.builders.diagram.swimlanes.spec import SwimlanesSlide
from decks.builders.diagram.venn.spec import VennSlide
from decks.builders.layout.agenda.spec import AgendaSlide
from decks.builders.layout.chapter.spec import ChapterSlide
from decks.builders.layout.contact.spec import ContactSlide
from decks.builders.layout.content.spec import ContentSlide
from decks.builders.layout.statement.spec import StatementSlide
from decks.builders.layout.title.spec import TitleSlide
from decks.builders.pictures.figure.spec import FigureSlide
from decks.builders.pictures.screenshot.spec import ScreenshotSlide
from decks.builders.programme.discussion.spec import DiscussionSlide
from decks.builders.programme.gantt.spec import GanttSlide
from decks.builders.programme.steps.spec import StepsSlide
from decks.builders.programme.timeline.spec import TimelineSlide
from decks.builders.programme.tracker.spec import TrackerSlide
from decks.models.theme import ThemeName

SlideSpec = Annotated[
    # analytics
    BubbleSlide
    | ExhibitSlide
    | MekkoSlide
    | TwoChartsSlide
    # body
    | FromToSlide
    | GlossarySlide
    | KeyFiguresSlide
    | PanelsSlide
    | RowsSlide
    | TableSlide
    | TerminalSlide
    # decisions
    | DecisionSlide
    | EvaluationSlide
    | ForAgainstSlide
    | OptionsSlide
    | RaciSlide
    | ScorecardSlide
    | SwotSlide
    # diagram
    | CycleSlide
    | DriverTreeSlide
    | FishboneSlide
    | FunnelSlide
    | LayersSlide
    | MatrixSlide
    | OrgSlide
    | PillarsSlide
    | ProcessSlide
    | PyramidSlide
    | SwimlanesSlide
    | VennSlide
    # layout
    | AgendaSlide
    | ChapterSlide
    | ContactSlide
    | ContentSlide
    | StatementSlide
    | TitleSlide
    # pictures
    | FigureSlide
    | ScreenshotSlide
    # programme
    | DiscussionSlide
    | GanttSlide
    | StepsSlide
    | TimelineSlide
    | TrackerSlide,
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
