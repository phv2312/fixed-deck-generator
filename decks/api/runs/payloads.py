from typing import Self

from pydantic import BaseModel, Field

from decks.api.runs.models import RunSnapshot, SlideProgress


class SlideProgressResponse(BaseModel):
    """One slide of the plan."""

    slide_id: str = Field(description="Id of the slide in the plan.")
    html: str | None = Field(description="The written slide, as a preview, or null.")

    @classmethod
    def from_progress(cls, progress: SlideProgress) -> Self:
        return cls(slide_id=progress.slide_id, html=progress.html)


class RunResponse(BaseModel):
    """What the writers of the deck do now."""

    running: int = Field(description="Writers that run or wait. 0: none.")
    slides: list[SlideProgressResponse] = Field(description="One entry for each plan slide.")

    @classmethod
    def from_snapshot(cls, snapshot: RunSnapshot) -> Self:
        slides = [SlideProgressResponse.from_progress(s) for s in snapshot.slides]
        return cls(running=snapshot.running, slides=slides)
