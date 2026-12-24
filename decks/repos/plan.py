from decks.models.plan import ContentBlock, Plan, PlannedSlide, PlannedSlideInput, PlannedSlidePatch
from decks.repos.base import ModelRepository
from decks.repos.exceptions import SlideNotFoundError
from decks.storages.interface import FileStorage


class PlanRepository:
    """The plan of one project. Each change counts one revision of the plan.

    It checks only that a slide exists. The caller checks the meta facts.
    """

    def __init__(self, storage: FileStorage, key: str) -> None:
        self._plans = ModelRepository(Plan, storage, key)

    async def get(self) -> Plan:
        return (await self._plans.load()) or Plan()

    async def save(self, plan: Plan) -> None:
        await self._plans.save(plan)

    async def commit(self, plan: Plan) -> Plan:
        saved = plan.model_copy(update={"revision": plan.revision + 1})
        await self.save(saved)
        return saved

    async def add_slide(
        self,
        *,
        after_id: str | None,
        purpose: str,
        title: str,
        content: ContentBlock,
        added: bool = False,
    ) -> tuple[PlannedSlide, Plan]:
        plan = await self.get()
        self._require_after(plan, after_id)
        draft = PlannedSlide(
            id=plan.next_slide_id, purpose=purpose, title=title, content=content, added=added
        )
        return draft, await self.commit(plan.with_slides_inserted([draft], after_id))

    async def add_slides(
        self, slides: list[PlannedSlideInput], *, after_id: str | None, added: bool = False
    ) -> tuple[list[str], Plan]:
        plan = await self.get()
        self._require_after(plan, after_id)
        drafts = plan.drafts_from(slides, added=added)
        saved = await self.commit(plan.with_slides_inserted(drafts, after_id))
        return [draft.id for draft in drafts], saved

    async def update_slide(self, slide_id: str, patch: PlannedSlidePatch) -> Plan:
        plan = await self.get()
        changed = self._slide(plan, slide_id).patched(patch)
        return await self.commit(plan.with_slide_replaced(changed))

    async def remove_slide(self, slide_id: str) -> Plan:
        plan = await self.get()
        self._slide(plan, slide_id)
        return await self.commit(plan.without_slide(slide_id))

    async def move_slide(self, slide_id: str, after_id: str | None) -> Plan:
        plan = await self.get()
        self._slide(plan, slide_id)
        self._require_after(plan, after_id)
        if after_id == slide_id:  # the slide cannot go after itself
            raise SlideNotFoundError(after_id)
        return await self.commit(plan.with_slide_moved(slide_id, after_id))

    def _slide(self, plan: Plan, slide_id: str) -> PlannedSlide:
        draft = plan.slide(slide_id)
        if draft is None:
            raise SlideNotFoundError(slide_id)
        return draft

    def _require_after(self, plan: Plan, after_id: str | None) -> None:
        if after_id is not None:
            self._slide(plan, after_id)
