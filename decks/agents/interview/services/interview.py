from typing import Self

from decks.agents.context import ProjectContext
from decks.agents.exceptions import (
    MetaLengthMismatchError,
    PlanIncompleteError,
    PlanMetaMissingError,
)
from decks.models.plan import (
    ContentBlock,
    Plan,
    PlannedSlide,
    PlannedSlideInput,
    PlannedSlidePatch,
)
from decks.repos import PlanRepository


class InterviewService:
    def __init__(self, plan: PlanRepository) -> None:
        self._plan = plan

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(ctx.repos.plan)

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
        content: ContentBlock,
        added: bool = False,
    ) -> tuple[PlannedSlide, Plan]:
        self._require_meta(await self._plan.get())
        draft, saved = await self._plan.add_slide(
            after_id=after_id, purpose=purpose, title=title, content=content, added=added
        )
        return draft, saved

    async def add_slides(self, slides: list[PlannedSlideInput], *, after_id: str | None) -> Plan:
        self._require_meta(await self._plan.get())
        return await self._plan.add_slides(slides, after_id=after_id)

    async def move_slide(self, slide_id: str, after_id: str | None) -> Plan:
        return await self._plan.move_slide(slide_id, after_id)

    async def update_slide(
        self, slide_id: str, patch: PlannedSlidePatch
    ) -> tuple[PlannedSlide, Plan]:
        draft, saved = await self._plan.update_slide(slide_id, patch)
        return draft, saved

    async def remove_slide(self, slide_id: str) -> Plan:
        return await self._plan.remove_slide(slide_id)

    async def approve(self) -> Plan:
        plan = await self._plan.get()
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        approved = plan.model_copy(update={"approved": True})
        await self._plan.save(approved)
        return approved

    async def _commit(self, plan: Plan) -> Plan:
        return await self._plan.commit(plan)

    def _require_meta(self, plan: Plan) -> None:
        gaps = plan.meta_gaps
        if gaps:
            raise PlanMetaMissingError(gaps)
