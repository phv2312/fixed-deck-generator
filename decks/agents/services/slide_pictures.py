from typing import Self

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.events import EventSink
from decks.agents.exceptions import (
    KindCannotShowPictureError,
    PictureNotFoundError,
)
from decks.agents.models import PlanUpdated
from decks.models.plan import PlannedSlide, PlannedSlidePatch
from decks.repos import AssetRepository, PlanRepository
from decks.repos.exceptions import SlideNotFoundError


class SlidePictures:
    """Put a picture of the project on a plan slide, in any phase."""

    def __init__(
        self,
        plan: PlanRepository,
        assets: AssetRepository,
        catalog: SlideCatalog,
        sink: EventSink,
    ) -> None:
        self._plan = plan
        self._assets = assets
        self._catalog = catalog
        self._sink = sink

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(ctx.repos.plan, ctx.repos.assets, ctx.catalog, ctx.sink)

    async def set(self, slide_id: str, image: str, *, kind: str | None = None) -> PlannedSlide:
        """Change the picture, and the kind when given. The rest of the content stays."""
        draft = (await self._plan.get()).slide(slide_id)
        if draft is None:
            raise SlideNotFoundError(slide_id)
        if not await self._assets.exists(image):
            raise PictureNotFoundError(image)
        target = self._catalog.resolve(kind or draft.kind)
        if target is None or target not in self._catalog or not self._catalog.shows_picture(target):
            allowed = ", ".join(self._catalog.picture_kinds)
            raise KindCannotShowPictureError(str(target), allowed)
        content = draft.content.model_copy(update={"image": image})
        patch = PlannedSlidePatch(kind=target, content=content)
        changed, saved = await self._plan.update_slide(slide_id, patch)
        await self._sink.emit(PlanUpdated.of(saved))
        return changed

    async def outline(self) -> list[str]:
        """One line for each plan slide, so that an agent can find a slide by its place."""
        plan = await self._plan.get()
        return [s.summary for s in plan.slides]
