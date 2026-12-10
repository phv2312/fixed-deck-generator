from typing import Self

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.events import EventSink
from decks.agents.exceptions import (
    MetaLengthMismatchError,
    PlanIncompleteError,
    PlanMetaMissingError,
    UnsupportedKindError,
)
from decks.agents.models import PlanUpdated
from decks.models.plan import (
    ContentBlock,
    Plan,
    PlannedSlide,
    PlannedSlideInput,
    PlannedSlidePatch,
)
from decks.repos import PlanRepository


class InterviewService:
    def __init__(
        self,
        plan: PlanRepository,
        sink: EventSink,
        catalog: SlideCatalog,
    ) -> None:
        self._plan = plan
        self._sink = sink
        self._catalog = catalog

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(ctx.repos.plan, ctx.sink, ctx.catalog)

    async def read(self) -> Plan:
        return await self._plan.get()

    async def set_metas(self, keys: list[str], values: list[str]) -> Plan:
        if len(keys) != len(values):
            raise MetaLengthMismatchError(len(keys), len(values))
        plan = await self._plan.get()
        for key, value in zip(keys, values, strict=True):
            plan = plan.add_meta(key, value)
        return await self._commit(plan)

    async def remove_meta(self, key: str) -> Plan:
        plan = await self._plan.get()
        return await self._commit(plan.remove_meta(key))

    async def add_slide(
        self,
        *,
        after_id: str | None,
        purpose: str,
        title: str,
        kind: str | None,
        content: ContentBlock,
    ) -> tuple[PlannedSlide, Plan]:
        self._check_kind(kind)
        self._require_meta(await self._plan.get())
        draft, saved = await self._plan.add_slide(
            after_id=after_id, purpose=purpose, title=title, kind=kind, content=content
        )
        await self._sink.emit(PlanUpdated.of(saved))
        return draft, saved

    async def add_slides(self, slides: list[PlannedSlideInput], *, after_id: str | None) -> Plan:
        for item in slides:
            self._check_kind(item.kind)
        self._require_meta(await self._plan.get())
        saved = await self._plan.add_slides(slides, after_id=after_id)
        await self._sink.emit(PlanUpdated.of(saved))
        return saved

    async def move_slide(self, slide_id: str, after_id: str | None) -> Plan:
        saved = await self._plan.move_slide(slide_id, after_id)
        await self._sink.emit(PlanUpdated.of(saved))
        return saved

    async def update_slide(
        self, slide_id: str, patch: PlannedSlidePatch
    ) -> tuple[PlannedSlide, Plan]:
        self._check_kind(patch.kind)
        draft, saved = await self._plan.update_slide(slide_id, patch)
        await self._sink.emit(PlanUpdated.of(saved))
        return draft, saved

    async def remove_slide(self, slide_id: str) -> Plan:
        saved = await self._plan.remove_slide(slide_id)
        await self._sink.emit(PlanUpdated.of(saved))
        return saved

    async def approve(self) -> Plan:
        plan = await self._plan.get()
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        approved = plan.model_copy(update={"approved": True})
        await self._plan.save(approved)
        return approved

    async def _commit(self, plan: Plan) -> Plan:
        saved = await self._plan.commit(plan)
        await self._sink.emit(PlanUpdated.of(saved))
        return saved

    def _require_meta(self, plan: Plan) -> None:
        gaps = plan.meta_gaps
        if gaps:
            raise PlanMetaMissingError(gaps)

    def _check_kind(self, kind: str | None) -> None:
        if kind is not None and kind not in self._catalog:
            raise UnsupportedKindError(kind)
