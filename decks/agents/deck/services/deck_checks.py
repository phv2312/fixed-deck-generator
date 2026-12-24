from typing import Self

from decks.agents.context import LayoutChecks, ProjectContext
from decks.agents.deck.models import CheckReport
from decks.agents.models import SlideIssue
from decks.models.slides import Slide
from decks.models.theme import ThemeName
from decks.repos import Repos
from decks.slides.models import SlideHtml


class DeckChecks:
    """Check the slides of a deck, and change its theme. No model writes."""

    def __init__(self, repos: Repos, checker: LayoutChecks) -> None:
        self._plan = repos.plan
        self._deck = repos.deck
        self._checker = checker

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(ctx.repos, ctx.checker)

    async def set_theme(self, theme: ThemeName) -> CheckReport:
        """Set the theme of the plan and the deck, and check every slide in it."""
        plan = await self._plan.commit((await self._plan.get()).model_copy(update={"theme": theme}))
        deck = await self._deck.find()
        if deck is None:
            return CheckReport.of([])
        await self._deck.commit(deck.model_copy(update={"theme": plan.effective_theme}))
        return await self.check(deck.slides, plan.effective_theme)

    async def check(self, slides: list[Slide], theme: ThemeName) -> CheckReport:
        """The layout problems of ``slides``."""
        sections = [SlideHtml(text=s.html) for s in slides]
        checks = await self._checker.measure(sections, theme)
        return CheckReport.of(
            [SlideIssue.of(s.id, i) for s, found in zip(slides, checks, strict=True) for i in found]
        )
