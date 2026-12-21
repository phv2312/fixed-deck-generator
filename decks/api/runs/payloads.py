from typing import Self

from pydantic import BaseModel, Field

from decks.jobs.models import HoldCode, Run, RunStatus, SlideTask, TaskStatus


class SlideTaskResponse(BaseModel):
    """One slide of a run."""

    slide_id: str
    status: TaskStatus
    hold: HoldCode | None = Field(description="Why the slide is held, or null.")
    html: str | None = Field(description="The written slide, as a preview, or null.")

    @classmethod
    def from_task(cls, task: SlideTask) -> Self:
        html = task.made.slide.html if task.made else None
        return cls(slide_id=task.slide_id, status=task.status, hold=task.hold, html=html)


class RunResponse(BaseModel):
    """One generation of the deck."""

    id: str
    status: RunStatus
    slides: list[SlideTaskResponse] = Field(description="The slides, in the order of the plan.")
    kept: list[str] = Field(description="Slides edited during the run, which were left as is.")

    @classmethod
    def from_run(cls, run: Run | None) -> Self | None:
        if run is None:
            return None
        slides = [SlideTaskResponse.from_task(t) for t in run.slides]
        return cls(id=run.id, status=run.status, slides=slides, kept=run.kept)
