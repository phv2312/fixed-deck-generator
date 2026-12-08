"""family=programme: Plans, timelines and project status."""

from decks.builders.base import BaseBuilder

from .discussion.builder import DiscussionBuilder
from .gantt.builder import GanttBuilder
from .steps.builder import StepsBuilder
from .timeline.builder import TimelineBuilder
from .tracker.builder import TrackerBuilder

FAMILY = "programme"
BUILDERS: list[type[BaseBuilder]] = [
    DiscussionBuilder,
    GanttBuilder,
    StepsBuilder,
    TimelineBuilder,
    TrackerBuilder,
]
