from decks.agents.deck.models import SpawnOrder
from decks.agents.exceptions import DeckBeingWrittenError, RunCancelledError, UnaskedRedrawError
from decks.jobs.models import Run
from decks.models.plan import Plan
from decks.repos import Repos
from decks.repos.exceptions import DeckMissingError, SlideNotFoundError


class OrderCheck:
    """Refuse an order that cannot work, or that would undo the words or work of the user."""

    def __init__(self, repos: Repos, plan: Plan, latest: Run | None) -> None:
        self._repos = repos
        self._plan = plan
        self._latest = latest
        self._running = latest if latest is not None and latest.status == "running" else None

    async def checked(self, order: SpawnOrder) -> SpawnOrder:
        """The order to do: as given, or the build that it stands for."""
        order = await self._as_build(order)
        await self._require_allowed(order)
        if not order.is_full:
            await self._require_slides(order)
        return order

    async def _as_build(self, order: SpawnOrder) -> SpawnOrder:
        """With no deck yet, an order for slides of the plan is the order to build it."""
        if not order.slide_ids or self._running or await self._repos.deck.find() is not None:
            return order
        for slide_id in order.slide_ids:
            if self._plan.slide(slide_id) is None:
                raise SlideNotFoundError(slide_id)
        return order.model_copy(update={"slide_ids": []})

    async def _require_allowed(self, order: SpawnOrder) -> None:
        if order.is_full and self._running is not None and self._running.full:
            raise DeckBeingWrittenError
        if order.request:
            return
        if self._latest is not None and self._latest.status == "cancelled":
            raise RunCancelledError
        if order.is_full and await self._repos.deck.find() is not None:
            raise UnaskedRedrawError

    async def _require_slides(self, order: SpawnOrder) -> None:
        """Each slide of the order is in the plan, and in the deck or in the running run."""
        deck = await self._repos.deck.find()
        if deck is None and self._running is None:  # new slides only: no deck to add them to
            raise DeckMissingError
        for slide_id in [*order.slide_ids, order.after_id]:
            if slide_id is None:
                continue
            drawn = deck is not None and deck.index_of(slide_id) is not None
            queued = self._running is not None and self._running.find(slide_id) is not None
            if self._plan.slide(slide_id) is None or not (drawn or queued):
                raise SlideNotFoundError(slide_id)
