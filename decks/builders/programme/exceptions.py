from dataclasses import dataclass

from decks.models.exceptions import ModelError


@dataclass
class GanttRangeError(ModelError):
    TEMPLATE = "gantt: '{name}' must satisfy 0 <= start <= end < {periods}"
    name: str
    periods: int
