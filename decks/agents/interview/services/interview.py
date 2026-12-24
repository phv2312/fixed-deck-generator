from typing import Self

from decks.agents.context import ProjectContext
from decks.agents.exceptions import (
    PlanIncompleteError,
    PlanMetaMissingError,
)
from decks.models.plan import Plan, PlannedSlideInput, PlannedSlidePatch
from decks.models.theme import ThemeName
from decks.repos import PlanRepository


class InterviewService:
    def __init__(self, plan: PlanRepository) -> None:
        self._plan = plan

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(ctx.repos.plan)

    async def set_meta(self, *, audience: str | None, theme: ThemeName | None) -> Plan:
        given = {"audience": audience, "theme": theme}
        plan = await self._plan.get()
        changed = plan.model_copy(update={k: v for k, v in given.items() if v})
        return await self._plan.commit(changed)

    async def add_slides(
        self, slides: list[PlannedSlideInput], *, after_id: str | None, added: bool = False
    ) -> tuple[list[str], Plan]:
        """Add ``slides`` and return their ids with the saved plan."""
        self._require_meta(await self._plan.get())
        return await self._plan.add_slides(slides, after_id=after_id, added=added)

    async def move_slide(self, slide_id: str, after_id: str | None) -> Plan:
        return await self._plan.move_slide(slide_id, after_id)

    async def update_slide(self, slide_id: str, patch: PlannedSlidePatch) -> Plan:
        return await self._plan.update_slide(slide_id, patch)

    async def remove_slide(self, slide_id: str) -> Plan:
        return await self._plan.remove_slide(slide_id)

    async def approve(self) -> Plan:
        plan = await self._plan.get()
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        approved = plan.model_copy(update={"approved": True})
        await self._plan.save(approved)
        return approved

    def _require_meta(self, plan: Plan) -> None:
        gaps = plan.meta_gaps
        if gaps:
            raise PlanMetaMissingError(gaps)
