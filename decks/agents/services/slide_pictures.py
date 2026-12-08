from decks.agents.catalog import SlideCatalog
from decks.agents.exceptions import (
    KindCannotShowPictureError,
    PictureNotFoundError,
    SlideNotFoundError,
)
from decks.agents.interview.services.interview import InterviewService
from decks.models.plan import SlideDraft, SlideDraftPatch
from decks.repos import Repos


class SlidePictures:
    """Put a picture of the project on a plan slide, in any phase."""

    def __init__(self, repos: Repos, interview: InterviewService, catalog: SlideCatalog) -> None:
        self._repos = repos
        self._interview = interview
        self._catalog = catalog

    async def set(self, slide_id: str, image: str, *, kind: str | None = None) -> SlideDraft:
        """Change the picture, and the kind when given. The rest of the content stays."""
        draft = (await self._interview.read()).slide(slide_id)
        if draft is None:
            raise SlideNotFoundError(slide_id)
        if not await self._repos.assets.exists(image):
            raise PictureNotFoundError(image)
        target = self._catalog.resolve(kind or draft.kind)
        if target is None or target not in self._catalog or not self._catalog.shows_picture(target):
            allowed = ", ".join(self._catalog.picture_kinds)
            raise KindCannotShowPictureError(str(target), allowed)
        content = draft.content.model_copy(update={"image": image})
        patch = SlideDraftPatch(kind=target, content=content)
        change = await self._interview.update_slide(slide_id, patch, keep_phase=True)
        return change.draft

    async def outline(self) -> list[str]:
        """One line for each plan slide, so that an agent can find a slide by its place."""
        plan = await self._interview.read()
        built = (await self._repos.project.load_state()).built
        return [
            f"{s.summary} [edited by hand]" if s.id in built and built[s.id].edited else s.summary
            for s in plan.slides
        ]
