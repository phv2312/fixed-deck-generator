import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol, Self

from decks.agents.events import EventSink
from decks.agents.usage import UsageMeter
from decks.models.orders import SpawnOrder
from decks.models.theme import ThemeName
from decks.models.usage import TokenUsage
from decks.repos import Repos
from decks.slides.models import Issue, SlideHtml


class DeckRuns(Protocol):
    """The background writers of the deck, as the deck agent directs them."""

    async def spawn(self, project_id: str, order: SpawnOrder, *, key: str) -> str: ...

    async def steer(
        self, project_id: str, text: str, slide_ids: list[str], *, restart: bool, key: str
    ) -> tuple[list[str], list[str]]: ...

    async def close_tasks(self, project_id: str, slide_ids: list[str], *, key: str) -> None: ...

    async def ask(
        self, project_id: str, text: str, *, options: list[str], slide_id: str | None = None
    ) -> None: ...

    async def state(self, project_id: str) -> dict[str, str]: ...

    async def tool_called(
        self, project_id: str, name: str, arguments: str, *, failed: bool
    ) -> None: ...

    async def reports(self, project_id: str) -> dict[int, str]: ...

    async def ack(self, ids: list[int]) -> None: ...


class LayoutChecks(Protocol):
    """The checks of slides that need no model."""

    async def check_all(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]: ...


@dataclass
class ProjectContext:
    repos: Repos
    sink: EventSink
    checker: LayoutChecks
    jobs: DeckRuns | None = None  # only a turn of an agent can direct writers
    request: str = ""  # the message of the user that this turn answers
    meter: UsageMeter = field(default_factory=UsageMeter)  # tokens of this turn, not stored yet
    run_usage: Callable[[], TokenUsage] | None = None  # reads the main run, while it runs
    plan_checks: int = 0  # final_check calls of this turn
    failed_calls: set[str] = field(default_factory=set)  # ids of the tool calls that failed
    # Tool calls of one turn can run in parallel. An edit reads the deck, then commits it, so
    # two edits at the same time would lose one change.
    edit_lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    def mark_failed(self, call_id: str) -> None:
        self.failed_calls.add(call_id)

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
            pending = pending.plus(self.run_usage())
        await self.repos.usage.ensure_available(pending)

    @classmethod
    def create(
        cls,
        repos: Repos,
        *,
        checker: LayoutChecks,
        sink: EventSink | None = None,
        jobs: DeckRuns | None = None,
    ) -> Self:
        """Collect what the services of one project share. Call it once per turn."""
        return cls(
            repos=repos,
            sink=sink if sink is not None else EventSink(),
            checker=checker,
            jobs=jobs,
        )
