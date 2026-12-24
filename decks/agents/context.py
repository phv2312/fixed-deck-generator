from dataclasses import dataclass, field
from typing import Protocol, Self

from decks.agents.usage import UsageMeter
from decks.models.theme import ThemeName
from decks.repos import Repos
from decks.slides.models import Issue, SlideHtml


class LayoutChecks(Protocol):
    """The checks of slides that need no model."""

    async def check_all(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]: ...


@dataclass
class ProjectContext:
    repos: Repos
    checker: LayoutChecks
    meter: UsageMeter = field(default_factory=UsageMeter)  # tokens of this turn, not stored yet
    plan_checks: int = 0  # final_check calls of this turn

    def count_plan_check(self) -> int:
        """Count one final_check call and return how many this turn has made."""
        self.plan_checks += 1
        return self.plan_checks

    @classmethod
    def create(cls, repos: Repos, *, checker: LayoutChecks) -> Self:
        """Collect what the services of one project share. Call it once per turn."""
        return cls(repos=repos, checker=checker)
