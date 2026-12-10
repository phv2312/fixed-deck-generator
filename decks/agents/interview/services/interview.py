from typing import Self, get_args

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.events import EventSink
from decks.agents.exceptions import (
    InvalidSlideCountError,
    InvalidThemeError,
    MetaLengthMismatchError,
    PlanIncompleteError,
    PlanMetaMissingError,
    UnsupportedKindError,
)
from decks.agents.models import PlanUpdated
from decks.models.plan import (
    ContentBlock,
    Plan,
    SlideDraft,
    SlideDraftPatch,
    SlideInput,
)
from decks.models.theme import ThemeName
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
            plan = self._with_meta(plan, key, value)
        return await self._commit(plan)

    def _with_meta(self, plan: Plan, key: str, value: str) -> Plan:
        if key == "theme":
            allowed = list(get_args(ThemeName))
            if value not in allowed:
                raise InvalidThemeError(value, allowed)
            return plan.model_copy(update={"theme": value})
        if key == "slide_count" and not (value.isdecimal() and int(value) > 0):
            raise InvalidSlideCountError(value)
        return plan.model_copy(update={"meta": {**plan.meta, key: value}})

    async def remove_meta(self, key: str) -> Plan:
        plan = await self._plan.get()
        if key == "theme":
            edit = plan.model_copy(update={"theme": None})
        else:
            edit = plan.model_copy(
                update={"meta": {k: v for k, v in plan.meta.items() if k != key}}
            )
        return await self._commit(edit)

    async def add_slide(
        self,
        *,
        after_id: str | None,
        purpose: str,
        title: str,
        kind: str | None,
        content: ContentBlock,
    ) -> tuple[SlideDraft, Plan]:
        self._check_kind(kind)
        self._require_meta(await self._plan.get())
        draft, saved = await self._plan.add_slide(
            after_id=after_id, purpose=purpose, title=title, kind=kind, content=content
        )
        await self._sink.emit(PlanUpdated.of(saved))
        return draft, saved

    async def add_slides(self, slides: list[SlideInput], *, after_id: str | None) -> Plan:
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

    async def update_slide(self, slide_id: str, patch: SlideDraftPatch) -> tuple[SlideDraft, Plan]:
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
