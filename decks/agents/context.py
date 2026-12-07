from dataclasses import dataclass
from typing import Self

from agents import RunConfig

from decks.agents.catalog import SlideCatalog
from decks.agents.deck.services.fallback import SlideFallback
from decks.agents.deck.services.fitter import LayoutFitter
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.events import EventSink
from decks.agents.interview.services.interview import InterviewService
from decks.agents.interview.services.variety import VarietyPolicy
from decks.agents.services.checker import DeckChecker
from decks.agents.services.deck_editor import DeckEditor
from decks.models.build import Phase
from decks.models.theme import ThemeName
from decks.repos import Repos
from decks.visuals.service import VisualService


@dataclass
class ProjectContext:
    """Repositories, services and the event sink of one project turn."""

    repos: Repos
    sink: EventSink
    catalog: SlideCatalog
    checker: DeckChecker
    interview: InterviewService
    generator: DeckGenerator
    editor: DeckEditor
    visuals: VisualService

    async def phase(self) -> Phase:
        """Current phase of the project."""
        return (await self.repos.project.load_state()).phase

    async def deck_enabled(self) -> bool:
        """Whether deck work is allowed: the plan is approved and complete."""
        plan = await self.repos.plan.load()
        return plan is not None and plan.approved and not plan.missing

    @classmethod
    def create(
        cls,
        repos: Repos,
        *,
        sink: EventSink | None = None,
        slide_catalog: SlideCatalog | None = None,
        run_config: RunConfig | None = None,
        visuals: VisualService | None = None,
    ) -> Self:
        """Wire the services of one project from shared collaborators. Call it once per turn."""
        sink = sink if sink is not None else EventSink()
        catalog = slide_catalog if slide_catalog is not None else SlideCatalog()
        checker = DeckChecker()

        visuals = visuals if visuals is not None else VisualService(repos.assets)
        variety = VarietyPolicy(catalog, visuals_available=visuals.available)
        return cls(
            repos=repos,
            sink=sink,
            catalog=catalog,
            checker=checker,
            interview=InterviewService(repos, sink, catalog, variety=variety),
            generator=DeckGenerator(
                repos,
                sink,
                catalog,
                checker,
                fallbacks=SlideFallback(catalog),
                fitter=LayoutFitter(),
                run_config=run_config,
                visuals=visuals,
            ),
            editor=DeckEditor(repos, checker),
            visuals=visuals,
        )


@dataclass
class ElementContext:
    """One AI edit: the element, and the services that its tools use.

    A tool takes no slide or element id. It acts on ``element_id`` only, so the agent cannot
    change another element.
    """

    repos: Repos
    editor: DeckEditor
    visuals: VisualService
    slide_id: str
    element_id: str
    theme: ThemeName
    parent_visual: str | None = None
