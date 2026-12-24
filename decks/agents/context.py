from dataclasses import dataclass, field
from typing import Protocol, Self

from decks.agents.usage import UsageMeter
from decks.models.theme import ThemeName
from decks.repos import Repos
from decks.slides.models import Issue, SlideHtml


class LayoutChecks(Protocol):
    """The checks of slides that need no model."""

    async def measure(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]: ...


@dataclass
class ProjectContext:
    repos: Repos
    checker: LayoutChecks
    meter: UsageMeter = field(default_factory=UsageMeter)  # tokens of this turn, not stored yet

    @classmethod
    def create(cls, repos: Repos, *, checker: LayoutChecks) -> Self:
        """Collect what the services of one project share. Call it once per turn."""
        return cls(repos=repos, checker=checker)
