import asyncio
from dataclasses import dataclass, field
from typing import Protocol, Self

from agents import RunConfig
from agents.usage import Usage

from decks.agents.deck.services.writer import SlideWriter
from decks.agents.events import EventSink
from decks.agents.usage import UsageMeter, usage_of
from decks.repos import Repos


class DeckJobStarter(Protocol):
    """Starts the background generation of a deck and returns the run id."""

    async def start(self, project_id: str) -> str: ...


@dataclass
class ProjectContext:
    repos: Repos
    sink: EventSink
    writer: SlideWriter
    run_config: RunConfig | None = None
    jobs: DeckJobStarter | None = None  # only a chat turn can start a generation
    meter: UsageMeter = field(default_factory=UsageMeter)  # tokens of this turn, not stored yet
    run_usage: Usage | None = None  # usage of the main agent run, while it runs
    plan_checks: int = 0  # final_check calls of this turn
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

    @classmethod
    def create(
        cls,
        repos: Repos,
        *,
        writer: SlideWriter,
        sink: EventSink | None = None,
        run_config: RunConfig | None = None,
        jobs: DeckJobStarter | None = None,
    ) -> Self:
        """Collect what the services of one project share. Call it once per turn."""
        return cls(
            repos=repos,
            sink=sink if sink is not None else EventSink(),
            writer=writer,
            run_config=run_config,
            jobs=jobs,
        )
