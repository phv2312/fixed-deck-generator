import asyncio
from dataclasses import dataclass, field
from typing import Self

from agents import RunConfig
from agents.usage import Usage

from decks.agents.catalog import SlideCatalog
from decks.agents.events import EventSink
from decks.agents.exceptions import RepairBudgetExceededError
from decks.agents.usage import UsageMeter, usage_of
from decks.repos import Repos
from decks.visuals.service import VisualService

MAX_REPAIRS = 3


@dataclass
class ProjectContext:
    repos: Repos
    sink: EventSink
    catalog: SlideCatalog
    visuals: VisualService
    run_config: RunConfig | None = None
    meter: UsageMeter = field(default_factory=UsageMeter)  # tokens of this turn, not stored yet
    run_usage: Usage | None = None  # usage of the main agent run, while it runs
    plan_checks: int = 0  # final_check calls of this turn
    repairs_remaining: int = MAX_REPAIRS  # fix_slide calls that are left in this turn
    # Tool calls of one turn can run in parallel. An edit reads the deck, then commits it, so
    # two edits at the same time would lose one change.
    edit_lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    def count_plan_check(self) -> int:
        """Count one final_check call and return how many this turn has made."""
        self.plan_checks += 1
        return self.plan_checks

    async def ensure_budget(self) -> None:
        """Raise ``TokenBudgetExceededError`` when the stored and the pending tokens use it up.

        The pending tokens are those of the runs that are done and of the main run so far.
        """
        pending = self.meter.total
        if self.run_usage is not None:
            pending = pending.plus(usage_of(self.run_usage))
        await self.repos.usage.ensure_available(pending)

    def reset_repairs(self) -> None:
        self.repairs_remaining = MAX_REPAIRS

    def use_repair(self) -> int:
        """Count one repair and return how many are left. Raise when none are left."""
        if self.repairs_remaining <= 0:
            raise RepairBudgetExceededError(self.repos.project_id)
        self.repairs_remaining -= 1
        return self.repairs_remaining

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
        """Collect what the services of one project share. Call it once per turn."""
        return cls(
            repos=repos,
            sink=sink if sink is not None else EventSink(),
            catalog=slide_catalog if slide_catalog is not None else SlideCatalog(),
            visuals=visuals if visuals is not None else VisualService(repos.assets),
            run_config=run_config,
        )
